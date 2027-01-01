using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// Reconstructed from the recovered Assembly-CSharp.dll
// (sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9,
// Cpp2IL-lifted IL plus ILSpy 11.3.0.10298 decompilation):
//   Awake 0x3c0f0, OnDestroy 0x3c12c, SetActions 0x3c160, SetPicks 0x3c22c,
//   SetActiveRow 0x3c2f8, Build 0x3c470, ApplyTexts 0x3d158, NewText 0x3d510,
//   CopyStyle 0x3d88c, AddLayoutHeight 0x3dab8, Stretch 0x3db34, .ctor 0x3db94.
//
// HYPOTHESIS: the Cpp2IL lift drops several struct/field loads and branch
// bodies silently. The affected expressions below are reconstructed from the
// surviving constants, serialized field names/tooltips and sibling code:
//   - .ctor defaults: titleColor and rowTextColor both load a lost static
//     Color constant ("Unmanaged memory load: [181F44CC0]" in the lifted IL);
//     rowColor, badgeColor and pickColor load a lost Color local. They are
//     left as default(Color) here instead of inventing values. The surviving
//     defaults are restored as field initializers: titleFontSize=34,
//     titleSpacing=8f, rowSpacing=8f, rowFontSize=24, laterRowAlpha=0.55f.
//   - SetActiveRow(int): the lifted loop tests `i == active` twice and indexes
//     rowBackgrounds[i], badges[i], rowTexts[i], but both arms of each test
//     are empty (the field loads and fade math were dropped). Restored as:
//     the active row uses rowColor / badgeColor / rowTextColor directly and
//     the other rows use the same colors with alpha multiplied by
//     laterRowAlpha. All four fields exist for this purpose (the tooltips say
//     "Alpha of rows 2 and 3 (row 1 is the very next action)" and "Rows 2 and
//     3 use it faded"), so this shape is high confidence; the exact fade
//     formula (rgb kept, a * laterRowAlpha) is HYPOTHESIS.
//   - Build(): all TextAnchor arguments were lost (single uninitialized local).
//     Restored as Title=MiddleCenter, Number=MiddleCenter, Label=MiddleLeft,
//     Pick=MiddleRight (HYPOTHESIS: Label and Pick are full-row stretches, so
//     opposite left/right alignment is required for them not to overlap; the
//     number is centered in its round badge and the title centered on top).
//   - Build(): the badge RectTransform anchorMin/anchorMax/pivot/sizeDelta/
//     anchoredPosition all read the same uninitialized Vector2 in the lift.
//     Restored as a left-middle anchored badge of size badgeD x badgeD at
//     x = (rowH - badgeD) * 0.5f + 4f, reusing the exact leading term of the
//     surviving label-left formula ((rowH - badgeD) * 0.5f + 4f + badgeD + 12f).
//     pivot=(0,0.5) and the vertical anchor=(0,0.5) are HYPOTHESIS.
//   - Build(): the "Number" Text fontSize and Color arguments were dropped
//     (uninitialized locals). Restored as fontSize=Mathf.RoundToInt(badgeD*0.55f)
//     and Color.white (HYPOTHESIS; no constant or field load survives).
//   - Build(): the row background color loads (this+54 / this+58) were dropped;
//     restored as rowColor (HYPOTHESIS). The badge image Color local was
//     dropped; restored as badgeColor (HYPOTHESIS, tooltip calls it the
//     "Number badge color (row 1)").
//   - Build(): the lift keeps a dead computation `(i != 0 ? 0.8f : 1f) * <lost
//     field>` before the Label call; its result is never consumed by any
//     surviving call (Label receives rowTextColor directly at IL_0a08), so it
//     is omitted here and treated as a lifted-CFG leftover (HYPOTHESIS).
//   - Build(): the lift emits `badges.Add(component); badges.Add(null);`. Every
//     other per-row list gets exactly one entry and SetActiveRow indexes
//     badges[i] with rowBackgrounds.Count, so a literal null entry would make
//     badges[1] null and throw. Restored as a single Add (HYPOTHESIS: the
//     second Add is a lift artifact).
//   - Stretch(RectTransform, float left, float right): all five setters load
//     one uninitialized Vector2 in the lift. Restored as standard full-stretch
//     (anchorMin=zero, anchorMax=one, pivot=center, offsetMin=(left,0),
//     offsetMax=(-right,0)) (HYPOTHESIS, conventional helper matching args).
//   - CopyStyle: the lifted AddComponent sequence lost its type token; restored
//     as AddComponent<Shadow>() and copying effectColor/effectDistance/
//     useGraphicAlpha from each source Shadow (HYPOTHESIS for the exact
//     component copy order; GetComponents<Shadow>() and field reads survive).
//   - AddLayoutHeight: preferredHeight store was dropped after minHeight;
//     restored as minHeight = preferredHeight = height (HYPOTHESIS, matches
//     the inline title LayoutElement which sets both).
//   - Build(): rect.rect.height (the box height for the 3-row split) was
//     dropped into an uninitialized Vector2 local; restored as rect.rect.height.
//   - ApplyTexts(): the row placeholder literal is U+2014 EM DASH "-"
//     (verified in ILSpy file output; stdout redirection drops non-ASCII on
//     this console).
public class ArinNextPanel : MonoBehaviour
{
    private const int RowCount = 3;

    [Header("Title")]
    [Tooltip("Copy the title look (font size, color, outline/shadow) from this Text, e.g. the gauge label. Empty = defaults below")]
    [SerializeField]
    private Text titleStyleFrom;

    [SerializeField]
    private int titleFontSize = 34;

    [SerializeField]
    private Color titleColor; // HYPOTHESIS: lifted .ctor loads a lost static Color constant; left default(Color)

    [Header("Rows")]
    [SerializeField]
    private float titleSpacing = 8f; // HYPOTHESIS: value survives in lifted .ctor

    [SerializeField]
    private float rowSpacing = 8f; // HYPOTHESIS: value survives in lifted .ctor

    [Tooltip("Row background height. 0 = split the box height between the 3 rows")]
    [SerializeField]
    private float rowHeight;

    [Tooltip("Number badge diameter. 0 = 68% of the row height")]
    [SerializeField]
    private float badgeSize;

    [SerializeField]
    private int rowFontSize = 24; // HYPOTHESIS: value survives in lifted .ctor

    [SerializeField]
    private Color rowColor; // HYPOTHESIS: lifted .ctor loads a lost Color local; left default(Color)

    [SerializeField]
    private Color rowTextColor; // HYPOTHESIS: lifted .ctor loads a lost static Color constant; left default(Color)

    [Tooltip("Number badge color (row 1). Rows 2 and 3 use it faded")]
    [SerializeField]
    private Color badgeColor; // HYPOTHESIS: lifted .ctor loads a lost Color local; left default(Color)

    [Tooltip("Alpha of rows 2 and 3 (row 1 is the very next action)")]
    [Range(0f, 1f)]
    [SerializeField]
    private float laterRowAlpha = 0.55f; // HYPOTHESIS: value survives in lifted .ctor

    [Tooltip("Color of the player's pick shown at the right end of each row")]
    [SerializeField]
    private Color pickColor; // HYPOTHESIS: lifted .ctor loads a lost Color local; left default(Color)

    private Text title;

    private readonly List<Text> rowTexts = new List<Text>();

    private readonly List<Text> pickTexts = new List<Text>();

    private readonly List<Image> rowBackgrounds = new List<Image>();

    private readonly List<Image> badges = new List<Image>();

    private readonly List<string> keys = new List<string>();

    private readonly List<string> picks = new List<string>();

    private void Awake()
    {
        Build();
        LanguageManager.OnLanguageChanged += ApplyTexts;
    }

    private void OnDestroy()
    {
        LanguageManager.OnLanguageChanged -= ApplyTexts;
    }

    public void SetActions(IList<string> actionKeys)
    {
        keys.Clear();
        if (actionKeys != null)
        {
            keys.AddRange(actionKeys);
        }
        ApplyTexts();
    }

    public void SetPicks(IList<string> pickKeys)
    {
        picks.Clear();
        if (pickKeys != null)
        {
            picks.AddRange(pickKeys);
        }
        ApplyTexts();
    }

    public void SetActiveRow(int index)
    {
        int active = index < 0 ? 0 : index;
        for (int i = 0; i < rowBackgrounds.Count; i++)
        {
            bool isActive = i == active;
            // HYPOTHESIS: the lifted IL leaves both arms of the i == active test empty; the
            // active row keeps the base colors and later rows fade only their alpha.
            rowBackgrounds[i].color = isActive
                ? rowColor
                : new Color(rowColor.r, rowColor.g, rowColor.b, rowColor.a * laterRowAlpha);
            badges[i].color = isActive
                ? badgeColor
                : new Color(badgeColor.r, badgeColor.g, badgeColor.b, badgeColor.a * laterRowAlpha);
            rowTexts[i].color = isActive
                ? rowTextColor
                : new Color(rowTextColor.r, rowTextColor.g, rowTextColor.b, rowTextColor.a * laterRowAlpha);
        }
    }

    private void Build()
    {
        RectTransform rect = (RectTransform)base.transform;
        VerticalLayoutGroup layout = base.gameObject.GetComponent<VerticalLayoutGroup>();
        if (layout == null)
        {
            layout = base.gameObject.AddComponent<VerticalLayoutGroup>();
        }
        layout.childControlWidth = true;
        layout.childControlHeight = true;
        layout.childForceExpandWidth = true;
        layout.childForceExpandHeight = false;
        layout.spacing = rowSpacing;

        title = NewText("Title", rect, titleFontSize, titleColor, TextAnchor.MiddleCenter); // HYPOTHESIS: alignment lost
        if (titleStyleFrom != null)
        {
            CopyStyle(titleStyleFrom, title);
        }
        float titleFontHeight = (float)title.fontSize * 1.3f;
        float titleBlockHeight = titleFontHeight + titleSpacing;
        float titleLayoutHeight = titleBlockHeight - rowSpacing;
        LayoutElement titleLayout = title.gameObject.AddComponent<LayoutElement>();
        titleLayout.minHeight = titleLayoutHeight;
        titleLayout.preferredHeight = titleLayoutHeight;

        float rowH;
        if (rowHeight > 0f)
        {
            rowH = rowHeight;
        }
        else
        {
            float available = rect.rect.height - titleBlockHeight - (rowSpacing + rowSpacing); // HYPOTHESIS: rect.rect.height load dropped in lift
            rowH = Mathf.Max((float)rowFontSize * 1.6f, available / (float)RowCount);
        }
        float badgeD = badgeSize > 0f ? badgeSize : rowH * 0.68f;
        float badgeInset = (rowH - badgeD) * 0.5f + 4f; // HYPOTHESIS: badge x-offset is the leading term of the surviving label-left formula

        for (int i = 0; i < RowCount; i++)
        {
            int number = i + 1;
            GameObject rowGo = new GameObject("Row" + number, typeof(RectTransform), typeof(Image));
            rowGo.transform.SetParent(rect, false);
            Image rowImage = rowGo.GetComponent<Image>();
            RoundedSprite.Apply(rowImage, 12f);
            rowImage.color = rowColor; // HYPOTHESIS: Color load dropped in lift
            rowImage.raycastTarget = false;
            rowBackgrounds.Add(rowImage);
            AddLayoutHeight(rowGo, rowH);

            GameObject badgeGo = new GameObject("Badge", typeof(RectTransform), typeof(Image));
            RectTransform badgeRect = (RectTransform)badgeGo.transform;
            badgeRect.SetParent(rowGo.transform, false);
            // HYPOTHESIS: all five values read one uninitialized Vector2 in the lift.
            badgeRect.anchorMin = new Vector2(0f, 0.5f);
            badgeRect.anchorMax = new Vector2(0f, 0.5f);
            badgeRect.pivot = new Vector2(0f, 0.5f);
            badgeRect.sizeDelta = new Vector2(badgeD, badgeD);
            badgeRect.anchoredPosition = new Vector2(badgeInset, 0f);
            Image badgeImage = badgeGo.GetComponent<Image>();
            RoundedSprite.Apply(badgeImage, badgeD * 0.5f);
            badgeImage.color = badgeColor; // HYPOTHESIS: Color local dropped in lift
            badgeImage.raycastTarget = false;
            badges.Add(badgeImage); // HYPOTHESIS: lift emits a second `badges.Add(null)` artifact

            Text numberText = NewText("Number", badgeRect, Mathf.RoundToInt(badgeD * 0.55f), Color.white, TextAnchor.MiddleCenter); // HYPOTHESIS: size/color/alignment lost
            numberText.fontStyle = FontStyle.Bold;
            numberText.text = number.ToString();
            Stretch(numberText.rectTransform, 0f, 0f);

            Text label = NewText("Label", rowGo.transform, rowFontSize, rowTextColor, TextAnchor.MiddleLeft); // HYPOTHESIS: alignment lost
            Stretch(label.rectTransform, (rowH - badgeD) * 0.5f + 4f + badgeD + 12f, 12f);
            rowTexts.Add(label);

            Text pick = NewText("Pick", rowGo.transform, rowFontSize - 2, pickColor, TextAnchor.MiddleRight); // HYPOTHESIS: alignment lost
            Stretch(pick.rectTransform, 12f, 14f);
            pickTexts.Add(pick);
        }
        ApplyTexts();
    }

    private void ApplyTexts()
    {
        if (title == null)
        {
            return;
        }
        Font font = LanguageManager.GetCurrentFont();
        if (font != null)
        {
            title.font = font;
            Text[] texts = GetComponentsInChildren<Text>(true);
            for (int i = 0; i < texts.Length; i++)
            {
                texts[i].font = font;
            }
        }
        title.text = LanguageManager.GetText("sm_arin_next");
        for (int j = 0; j < rowTexts.Count; j++)
        {
            string text = "—"; // U+2014 EM DASH placeholder for an empty action slot
            if (j < keys.Count && !string.IsNullOrEmpty(keys[j]))
            {
                text = LanguageManager.GetText(keys[j]);
            }
            rowTexts[j].text = text;
        }
        for (int k = 0; k < pickTexts.Count; k++)
        {
            string text2 = "";
            if (k < picks.Count && !string.IsNullOrEmpty(picks[k]))
            {
                text2 = LanguageManager.GetText(picks[k]);
            }
            pickTexts[k].text = text2;
        }
    }

    private static Text NewText(string name, Transform parent, int size, Color color, TextAnchor alignment)
    {
        GameObject go = new GameObject(name, typeof(RectTransform), typeof(Text));
        go.transform.SetParent(parent, false);
        Text text = go.GetComponent<Text>();
        text.fontSize = size;
        text.color = color;
        text.alignment = alignment;
        text.horizontalOverflow = HorizontalWrapMode.Overflow;
        text.verticalOverflow = VerticalWrapMode.Overflow;
        text.raycastTarget = false;
        return text;
    }

    private static void CopyStyle(Text from, Text to)
    {
        to.fontSize = from.fontSize;
        to.fontStyle = from.fontStyle;
        to.color = from.color;
        Shadow[] shadows = from.GetComponents<Shadow>();
        for (int i = 0; i < shadows.Length; i++)
        {
            Shadow source = shadows[i];
            Shadow copy = to.gameObject.AddComponent<Shadow>(); // HYPOTHESIS: component type token dropped in lift; Shadow matches GetComponents<Shadow>() and copied fields
            copy.effectColor = source.effectColor;
            copy.effectDistance = source.effectDistance;
            copy.useGraphicAlpha = source.useGraphicAlpha;
        }
    }

    private static void AddLayoutHeight(GameObject go, float height)
    {
        LayoutElement layout = go.AddComponent<LayoutElement>();
        layout.minHeight = height;
        layout.preferredHeight = height; // HYPOTHESIS: preferredHeight store dropped after minHeight in lift
    }

    private static void Stretch(RectTransform rect, float left, float right)
    {
        // HYPOTHESIS: the lift loses all five values into one uninitialized Vector2.
        rect.anchorMin = Vector2.zero;
        rect.anchorMax = Vector2.one;
        rect.pivot = new Vector2(0.5f, 0.5f);
        rect.offsetMin = new Vector2(left, 0f);
        rect.offsetMax = new Vector2(-right, 0f);
    }
}

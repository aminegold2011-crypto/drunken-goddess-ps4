using System;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	// Reconstructed from recovered Assembly-CSharp.dll IL (type WRMY.Lobby.SensitivityPage):
	// OnEnable RVA 0x18e99c, Pct 0x18ea0c, Avg 0x18eaa0, TopOff 0x18ead0, BottomOff 0x18eb68,
	// Lewdness 0x18ec80, TraitKey 0x18ed8c, DescKey 0x18ee64, Refresh 0x18f070,
	// FillName 0x18fcc8, Build 0x1901cc, FitDescription 0x191400, Place 0x191514,
	// NewText 0x1917fc, .ctor 0x19193c, .cctor 0x191990.
	//
	// Recovered directly from the lifted IL:
	//   * All control flow, field accesses, string literals and comparisons of OnEnable, Pct,
	//     Avg, TopOff, BottomOff, Lewdness, TraitKey, DescKey, Refresh, FillName, Build,
	//     FitDescription, Place and NewText.
	//   * Metadata literals: ClothesOffAbove=50, KoreanLanguage=2, W=1140, H=972,
	//     LineCX=862.5, LabelX=698, ValueRight=1024, TitleY=164.5, LewdY=474.5, TraitY=558,
	//     RowY={252,294,336,378,420}, BoxPadX=24, BoxPadY=20, DescMaxSize=24, DescMinSize=14.
	//   * RowKeys={"sens.mouth","sens.boobs","sens.pussy","sens.butt","sens.anal"}.
	//   * Geometry passed to NewText survives as the trailing float pairs (Title/Lewdness
	//     460x52, Label 220x46, Value 120x46, Tendency 238x46, TendencyValue 80x46). The
	//     helper calls pass the position literals explicitly: 632.5/138.5 (Title),
	//     698/RowY[i]-23 (Label), 904/RowY[i]-23 (Value), 632.5/448.5 (Lewdness),
	//     698/535 (Tendency), 944/535 (TendencyValue). DescriptionBox and Description use
	//     BoxRect and the BoxPadX/BoxPadY constants (24/20, and 48/40 total padding).
	//   * Explicit color loads: Title=Pink, Label[i]=Pink, Value[i]=Value, Description=BoxInk.
	//   * FillName Korean particles (the raw IL text dump printed non-ASCII literals as '?',
	//     while the UTF-16 user-string heap gives "{0}은(는)", "{0}이(가)", "{0}을(를)",
	//     "{0}과(와)" and final-consonant particles 은/이/을/과 vs 는/가/를/와).
	//
	// HYPOTHESIS: the lifted IL reports the original GameAssembly memory operands as zero
	// (unmanaged memory loads) and leaves some locals uninitialized. Those values cannot be
	// read from the dummy assembly; they are reconstructed from layout/context below and
	// marked individually with "HYPOTHESIS" comments:
	//   * Static readonly BoxRect, Pink, Value and BoxInk initializers.
	//   * Font size, alignment and font style of every NewText call (the lifted call sites
	//     pass uninitialized locals 100..103 for w/h/size/color, so the trailing geometry
	//     literals are restored to w/h and size/align/style are inferred).
	//   * Colors of Lewdness, Tendency and TendencyValue (no explicit color load survives).
	//   * Vector2 operands in Build's root setup and in Place (all five Vector2 setters share
	//     one uninitialized local in the lifted body).
	//   * The DescKey tier suffix digits 1/2/3 (local 116 is uninitialized at ToString in the
	//     lifted IL; the three thresholds num<40 / num<60 / >=60 are recovered).
	public class SensitivityPage : MonoBehaviour
	{
		[Header("Old texts (hidden)")]
		public GameObject oldContents;

		[Header("Arin layers")]
		public Image shirt;

		public GameObject pants;

		public GameObject legPants;

		public Sprite shirtPantsOn;

		public Sprite shirtPantsOff;

		public const float ClothesOffAbove = 50f;

		private const int KoreanLanguage = 2;

		private const float W = 1140f;

		private const float H = 972f;

		private const float LineCX = 862.5f;

		private const float LabelX = 698f;

		private const float ValueRight = 1024f;

		private const float TitleY = 164.5f;

		private const float LewdY = 474.5f;

		private const float TraitY = 558f;

		private static readonly float[] RowY = new float[5] { 252f, 294f, 336f, 378f, 420f };

		private static readonly Rect BoxRect;

		private const float BoxPadX = 24f;

		private const float BoxPadY = 20f;

		private static readonly string[] RowKeys;

		private static readonly Color Pink;

		private static readonly Color Value;

		private static readonly Color BoxInk;

		private RectTransform _root;

		private Font _font;

		private Text _title;

		private Text _lewd;

		private Text _trait;

		private Text _traitValue;

		private Text _desc;

		private readonly Text[] _labels;

		private readonly Text[] _values;

		private const int DescMaxSize = 24;

		private const int DescMinSize = 14;

		private void OnEnable()
		{
			if (oldContents != null)
			{
				oldContents.SetActive(false);
			}
			Build();
			Refresh();
		}

		private static int Pct(float v)
		{
			// The lifted call to Math.Floor pushed 0.0 because the float-to-double
			// conversion was dropped ("cvtss2sd xmm0,xmm6"); the argument is v.
			double num = Math.Floor(v);
			if (num < 0.0)
			{
				return 0;
			}
			if (num > 100.0)
			{
				return 100;
			}
			return (int)num;
		}

		private static float Avg(float a, float b)
		{
			float num = a + b;
			return num * 0.5f;
		}

		public static bool TopOff(PlayerData p)
		{
			// The lifted comparison sequence (!(boobsS < 50) && !(boobsS - 50 == 0))
			// is the binary comparison boobsS > ClothesOffAbove.
			return p.boobsS > ClothesOffAbove;
		}

		public static bool BottomOff(PlayerData p)
		{
			float num = p.buttS + p.pussyS;
			float num2 = num * 0.5f;
			if (num2 > ClothesOffAbove)
			{
				return true;
			}
			float num3 = p.analS + p.buttS;
			float num4 = num3 * 0.5f;
			// Recovered as !(num4 < 50) && !(num4 - 50 == 0), i.e. num4 > 50.
			return num4 > ClothesOffAbove;
		}

		public static int Lewdness(PlayerData p)
		{
			float num;
			if (p.smChoice == 1)
			{
				num = p.s;
			}
			else if (p.smChoice == 2)
			{
				num = p.m;
			}
			else
			{
				num = ((p.s < p.m) ? p.m : p.s);
			}
			return Pct(num);
		}

		public static string TraitKey(PlayerData p)
		{
			if (p.smChoice == 1)
			{
				return "sens.trait.sadist";
			}
			if (p.smChoice == 2)
			{
				return "sens.trait.masochist";
			}
			return "sens.trait.vanilla";
		}

		public static string DescKey(PlayerData p)
		{
			float num;
			if (p.smChoice == 1)
			{
				num = p.s;
			}
			else if (p.smChoice == 2)
			{
				num = p.m;
			}
			else
			{
				num = ((p.s < p.m) ? p.m : p.s);
			}
			int num2 = Pct(num);
			if (p.smChoice == 0 || num2 < 20)
			{
				return "sens.desc.vanilla";
			}
			string text = (p.smChoice == 1) ? "sens.desc.s" : "sens.desc.m";
			// HYPOTHESIS: the assignments to the tier local (uninitialized local 116 at the
			// lifted ToString call) were dropped. The three recovered thresholds (<40,
			// <60, >=60) map to the natural 1/2/3 suffixes (alternatives: 0/1/2).
			int tier;
			if (num2 < 40)
			{
				tier = 1;
			}
			else if (num2 < 60)
			{
				tier = 2;
			}
			else
			{
				tier = 3;
			}
			return text + tier.ToString();
		}

		public void Refresh()
		{
			if (DataManager.instance == null)
			{
				return;
			}
			// Original IL reads DataManager + 0x28 (the nowPlayer field).
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			if (nowPlayer == null || _root == null)
			{
				return;
			}
			Font currentFont = DataManager.instance.GetCurrentFont();
			if (currentFont != null && currentFont != _font)
			{
				_font = currentFont;
				Text[] componentsInChildren = _root.GetComponentsInChildren<Text>(true);
				for (int i = 0; i < componentsInChildren.Length; i++)
				{
					componentsInChildren[i].font = currentFont;
				}
			}
			float[] array = new float[5];
			// Field offsets read by the lifted IL (+0x88, +0x80, +0x8C, +0x94, +0x98)
			// correspond to PlayerData.mouthS, boobsS, pussyS, buttS and analS.
			array[0] = nowPlayer.mouthS;
			array[1] = nowPlayer.boobsS;
			array[2] = nowPlayer.pussyS;
			array[3] = nowPlayer.buttS;
			array[4] = nowPlayer.analS;
			_title.text = UIText.Get("sens.title");
			for (int j = 0; j < 5; j++)
			{
				_labels[j].text = UIText.Get(RowKeys[j]);
				// HYPOTHESIS: the clamp branches around Math.Floor only kept their
				// comparisons in the lifted IL (the assignments to the int result were
				// dropped). Restored as the same 0..100 clamp used by Pct, including the
				// recovered +0.0001f epsilon added before Floor.
				float num = array[j] + 0.0001f;
				double num2 = Math.Floor(num);
				int num3;
				if (num2 < 0.0)
				{
					num3 = 0;
				}
				else if (num2 > 100.0)
				{
					num3 = 100;
				}
				else
				{
					num3 = (int)num2;
				}
				_values[j].text = num3.ToString() + "%";
			}
			_lewd.text = UIText.Get("sens.lewd");
			// TraitKey(nowPlayer) is inlined in the lifted IL (smChoice +0x70).
			string traitKey;
			if (nowPlayer.smChoice == 1)
			{
				traitKey = "sens.trait.sadist";
			}
			else if (nowPlayer.smChoice == 2)
			{
				traitKey = "sens.trait.masochist";
			}
			else
			{
				traitKey = "sens.trait.vanilla";
			}
			_trait.text = UIText.Get("sens.trait") + " : <color=#000000>" + UIText.Get(traitKey) + "</color>";
			float selected;
			if (nowPlayer.smChoice == 1)
			{
				selected = nowPlayer.s;
			}
			else if (nowPlayer.smChoice == 2)
			{
				selected = nowPlayer.m;
			}
			else
			{
				selected = ((nowPlayer.s < nowPlayer.m) ? nowPlayer.m : nowPlayer.s);
			}
			int num4 = Pct(selected);
			_traitValue.text = num4.ToString() + "%";
			string name;
			if (string.IsNullOrEmpty(nowPlayer.playerName))
			{
				name = UIText.Get("sens.name_fallback");
			}
			else
			{
				name = nowPlayer.playerName;
			}
			// Same inlined selection/Pct and DescKey tiers as DescKey(nowPlayer).
			string text;
			if (nowPlayer.smChoice != 0 && num4 >= 20)
			{
				string text2 = (nowPlayer.smChoice == 1) ? "sens.desc.s" : "sens.desc.m";
				// HYPOTHESIS: tier digits 1/2/3, see DescKey.
				int num5;
				if (num4 < 40)
				{
					num5 = 1;
				}
				else if (num4 < 60)
				{
					num5 = 2;
				}
				else
				{
					num5 = 3;
				}
				text = text2 + num5.ToString();
			}
			else
			{
				text = "sens.desc.vanilla";
			}
			string text3 = UIText.Get(text);
			bool korean = UIText.Language == KoreanLanguage;
			_desc.text = FillName(text3, name, korean, bold: true);
			// FitDescription() is inlined in the lifted Refresh body.
			_desc.fontSize = DescMaxSize;
			float num6 = BoxRect.height - 40f;
			while (_desc.fontSize > DescMinSize && _desc.preferredHeight > num6)
			{
				_desc.fontSize--;
			}
			// BottomOff(nowPlayer) is inlined in the lifted IL: the first branch stores
			// true, the second branch restores the same !(<50) && !(==50) comparison.
			bool bottomOff;
			float num7 = (nowPlayer.buttS + nowPlayer.pussyS) * 0.5f;
			if (num7 > ClothesOffAbove)
			{
				bottomOff = true;
			}
			else
			{
				float num8 = (nowPlayer.analS + nowPlayer.buttS) * 0.5f;
				bottomOff = num8 > ClothesOffAbove;
			}
			if (shirt != null)
			{
				shirt.gameObject.SetActive(nowPlayer.boobsS < ClothesOffAbove || nowPlayer.boobsS == ClothesOffAbove);
				Sprite sprite = bottomOff ? shirtPantsOff : shirtPantsOn;
				if (sprite != null)
				{
					shirt.sprite = sprite;
				}
			}
			if (pants != null)
			{
				pants.SetActive(!bottomOff);
			}
			if (legPants != null)
			{
				legPants.SetActive(!bottomOff);
			}
		}

		public static string FillName(string text, string name, bool korean, bool bold = false)
		{
			if (string.IsNullOrEmpty(text))
			{
				return text;
			}
			string text2 = name ?? "";
			string text3 = text2;
			if (bold && !string.IsNullOrEmpty(text2) && text2.IndexOf('<') < 0 && text2.IndexOf('>') < 0)
			{
				text3 = "<b>" + text2 + "</b>";
			}
			string text4 = text;
			if (korean && !string.IsNullOrEmpty(text2))
			{
				char c = text2[text2.Length - 1];
				// The lifted range check ((c + 21504) truncated to 16 bits) > 11171 is the
				// Hangul syllable range c - 0xAC00 > 11171 (i.e. outside U+AC00..U+D7A3).
				if (c >= '\uAC00' && c <= '\uD7A3')
				{
					// The lifted remainder computation lost an "imul ebx" (modulo 28).
					// Three of the four particle ternaries compare the remainder to zero;
					// the first one's lifted condition reads the Hangul range check instead,
					// which is a lifting artifact. All four use the same final-consonant test.
					int num = (c - '\uAC00') % 28;
					bool hasFinal = num != 0;
					text4 = text.Replace("{0}은(는)", text3 + (hasFinal ? "은" : "는"));
					text4 = text4.Replace("{0}이(가)", text3 + (hasFinal ? "이" : "가"));
					text4 = text4.Replace("{0}을(를)", text3 + (hasFinal ? "을" : "를"));
					text4 = text4.Replace("{0}과(와)", text3 + (hasFinal ? "과" : "와"));
				}
			}
			return text4.Replace("{0}", text3);
		}

		private void Build()
		{
			if (_root != null)
			{
				return;
			}
			_font = ((DataManager.instance != null) ? DataManager.instance.GetCurrentFont() : null);
			GameObject gameObject = new GameObject("Layout", typeof(RectTransform));
			_root = (RectTransform)gameObject.transform;
			_root.SetParent(transform, false);
			// HYPOTHESIS: only the 0.5 literal survives for the root vectors; sizeDelta
			// carries 972 (H) and the 1140 literal (W). anchoredPosition was a dropped
			// UnityEngine.Vector2 static zero load and is restored to Vector2.zero.
			_root.pivot = new Vector2(0.5f, 0.5f);
			_root.anchorMax = new Vector2(0.5f, 0.5f);
			_root.anchorMin = new Vector2(0.5f, 0.5f);
			_root.sizeDelta = new Vector2(W, H);
			_root.anchoredPosition = Vector2.zero;
			if (oldContents != null)
			{
				_root.SetSiblingIndex(oldContents.transform.GetSiblingIndex() + 1);
			}
			else
			{
				Transform transform = base.transform.Find("XButton");
				if (transform != null)
				{
					_root.SetSiblingIndex(transform.GetSiblingIndex());
				}
			}
			// HYPOTHESIS: NewText's w/h/size/color arguments are lost in the lifted call
			// sites. The trailing literal pairs are w/h (verified against the layout: e.g.
			// LineCX=862.5 is the center of 632.5 + 460, ValueRight=1024 is 904 + 120 and
			// 944 + 80, TitleY/LewdY/TraitY are the vertical centers of the 52/46px rects).
			// Font sizes, alignments, styles and the Lewdness/Tendency colors below are
			// HYPOTHESIS values inferred from the layout and sibling label/value pattern.
			_title = NewText("Title", LineCX - 230f, TitleY - 26f, 460f, 52f, 36, Pink, TextAnchor.MiddleCenter, FontStyle.Bold);
			for (int i = 0; i < 5; i++)
			{
				_labels[i] = NewText("Label" + i, LabelX, RowY[i] - 23f, 220f, 46f, 24, Pink, TextAnchor.MiddleLeft, FontStyle.Normal);
				_values[i] = NewText("Value" + i, ValueRight - 120f, RowY[i] - 23f, 120f, 46f, 24, Value, TextAnchor.MiddleRight, FontStyle.Bold);
			}
			_lewd = NewText("Lewdness", LineCX - 230f, LewdY - 26f, 460f, 52f, 36, Pink, TextAnchor.MiddleCenter, FontStyle.Bold);
			_trait = NewText("Tendency", LabelX, TraitY - 23f, 238f, 46f, 24, Pink, TextAnchor.MiddleLeft, FontStyle.Normal);
			_trait.supportRichText = true;
			FitOneLine.Add(_trait, 18);
			_traitValue = NewText("TendencyValue", ValueRight - 80f, TraitY - 23f, 80f, 46f, 24, Value, TextAnchor.MiddleRight, FontStyle.Bold);
			RectTransform rectTransform = Place("DescriptionBox", BoxRect.x, BoxRect.y, BoxRect.width, BoxRect.height);
			Image image = rectTransform.gameObject.AddComponent<Image>();
			Sprite sprite = Resources.Load<Sprite>("Sensitivity/SensitivityBox");
			image.sprite = sprite;
			image.type = ((sprite != null && sprite.border != Vector4.zero) ? Image.Type.Sliced : Image.Type.Simple);
			image.raycastTarget = false;
			if (image.sprite == null)
			{
				Debug.LogWarning("[Sensitivity] Missing Resources/Sensitivity/SensitivityBox.png");
			}
			// The lifted IL subtracts the literal 48 (width) and 40 (height) and adds
			// 24 / 20 to BoxRect.x / BoxRect.y for the description padding.
			_desc = NewText("Description", BoxRect.x + BoxPadX, BoxRect.y + BoxPadY, BoxRect.width - 48f, BoxRect.height - 40f, DescMaxSize, BoxInk, TextAnchor.UpperLeft, FontStyle.Normal);
			_desc.lineSpacing = 1.15f;
			_desc.supportRichText = true;
			_desc.resizeTextForBestFit = false;
		}

		private void FitDescription()
		{
			_desc.fontSize = DescMaxSize;
			float num = BoxRect.height - 40f;
			while (_desc.fontSize > DescMinSize && _desc.preferredHeight > num)
			{
				_desc.fontSize--;
			}
		}

		private RectTransform Place(string name, float x, float y, float w, float h)
		{
			GameObject gameObject = new GameObject(name, typeof(RectTransform));
			RectTransform rectTransform = (RectTransform)gameObject.transform;
			rectTransform.SetParent(_root, false);
			// HYPOTHESIS: the lifted body loads one uninitialized Vector2 local for all
			// five setters, so the vector operands were dropped. The layout constants are
			// top-left coordinates measured downward inside the 1140x972 root (TitleY,
			// LewdY, TraitY and RowY are rect centers), so the anchors/pivot are the
			// top-left corner and anchoredPosition uses -y in uGUI's upward Y axis.
			rectTransform.anchorMax = new Vector2(0f, 1f);
			rectTransform.anchorMin = new Vector2(0f, 1f);
			rectTransform.pivot = new Vector2(0f, 1f);
			rectTransform.sizeDelta = new Vector2(w, h);
			rectTransform.anchoredPosition = new Vector2(x, 0f - y);
			return rectTransform;
		}

		private Text NewText(string name, float x, float y, float w, float h, int size, Color color, TextAnchor align, FontStyle style)
		{
			RectTransform rectTransform = Place(name, x, y, w, h);
			Text text = rectTransform.gameObject.AddComponent<Text>();
			text.font = _font;
			text.fontSize = size;
			text.fontStyle = style;
			text.color = color;
			text.alignment = align;
			text.horizontalOverflow = HorizontalWrapMode.Wrap;
			text.verticalOverflow = VerticalWrapMode.Truncate;
			text.supportRichText = false;
			text.raycastTarget = false;
			return text;
		}

		public SensitivityPage()
		{
			_labels = new Text[5];
			_values = new Text[5];
		}

		static SensitivityPage()
		{
			// HYPOTHESIS: the original .cctor read these readonly statics from GameAssembly
			// data ([181F45950] BoxRect, [181F44CB0] Pink, [181F44AA0] Value, and an
			// uninitialized Color local for BoxInk), which the dummy assembly does not
			// contain. Values below are layout-consistent placeholders for that missing
			// data, not recovered bytes:
			//   BoxRect: aligned with the Title/Lewdness column (x=LineCX-230=632.5,
			//     width=460), starting 19px below the Tendency row (y=581) and ending 42px
			//     above the panel bottom (y=600..930).
			//   Pink/Value/BoxInk: pink label accent, dark value text, dark description ink.
			BoxRect = new Rect(LineCX - 230f, 600f, 460f, 330f);
			RowKeys = new string[5] { "sens.mouth", "sens.boobs", "sens.pussy", "sens.butt", "sens.anal" };
			Pink = new Color(0.93f, 0.42f, 0.58f, 1f);
			Value = new Color(0.3f, 0.22f, 0.27f, 1f);
			BoxInk = new Color(0.23f, 0.17f, 0.19f, 1f);
		}
	}
}

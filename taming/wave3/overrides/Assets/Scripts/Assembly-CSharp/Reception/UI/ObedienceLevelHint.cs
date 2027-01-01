using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

// Reconstructed from the recovered Assembly-CSharp IL for Reception.UI.ObedienceLevelHint
// (ilspycmd -il dump: Awake RVA 0xd93fc, OnPointerEnter 0xd985c, OnPointerExit 0xd9ac0,
// OnDisable 0xd9b34, OnDestroy 0xd9ba8, BuildText 0xd9c14, Key 0xda73c, Format 0xda814,
// CurrentFont 0xda874, Build 0xda9c4, Place 0xdb7f8, .ctor 0xdb900, .cctor 0xdb914;
// ILSpy 11.3.0.10298 decompilation of the lifted Assembly-CSharp.dll).
//
// HYPOTHESIS ledger (Cpp2IL lift losses):
//  - Awake: the lifted IL has two distinct Vector2 locals feeding the four
//    anchor/offset setters and a Color local for Image.color.  Restored the
//    standard full-stretch hover-area idiom (anchorMin 0,0 / anchorMax 1,1 /
//    zero offsets) and Color.clear; the raw components were not in the lift.
//  - OnPointerEnter / CurrentFont: the font source was lifted as an
//    unmanaged-load chain on LangManager.Instance; the surviving field offsets
//    and the Font cast match LangManager.Instance.CurrentData.fontAsset
//    (LanguageData.fontAsset), falling back to the built-in LegacyRuntime.ttf.
//  - BuildText: the boxed argument stores for the snap/next-snap Format calls
//    were dropped by the lift.  The threshold ladder survives exactly
//    (<=5:2, 6-7:3, 8-10:4, 11-14:5, 15-18:6, 19-23:7, >23:-1).  Restored:
//    "snap" receives the current tier, "next_snap" receives (next tier, next
//    level) and "next_no_snap" receives the next level.  The level Format and
//    max-level suffix are IL-confirmed.
//  - BuildText: ColorUtility.ToHtmlStringRGB's Color operand was dropped;
//    restored as TitleColor, the heading color paired with LineColor (loaded
//    for _text.color below).
//  - Build: the anchorMax/anchorMin/pivot Vector2 constant collapsed into one
//    uninitialised float local (all three setters share it in the lift);
//    restored as the top-left anchor/pivot (0,1).  RectOffset construction lost
//    its integer constants; restored as symmetric Padding on all four sides.
//    The static BoxColor/TitleColor/LineColor literals were lifted as three
//    unmanaged memory loads (0x181F44DF0, 0x181F44E70, 0x181F44CC0) with no
//    float components in the recovered IL, so they stay default(Color) rather
//    than inventing values.  The two indirect calls on _text after fontSize
//    are restored as font = CurrentFont() and color = LineColor.
//  - Place: the Vector3/Vector2 stores into the locals feeding
//    Transform.set_position and RectTransform.set_anchoredPosition were lost;
//    restored as the bottom-left world corner nudged by (Padding, -Gap).
namespace Reception.UI;

public class ObedienceLevelHint : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	private const int FontSize = 22;

	private const float Padding = 14f;

	private const float Gap = 12f;

	private static readonly Color BoxColor;

	private static readonly Color TitleColor;

	private static readonly Color LineColor;

	private RectTransform _box;

	private Text _text;

	private void Awake()
	{
		GameObject hoverArea = new GameObject("HintHoverArea", typeof(RectTransform), typeof(Image));
		RectTransform rect = hoverArea.transform as RectTransform;
		if (rect == null)
		{
			return;
		}
		rect.SetParent(base.transform, false);
		rect.SetAsFirstSibling();
		rect.anchorMin = Vector2.zero;
		rect.anchorMax = Vector2.one;
		rect.offsetMax = Vector2.zero;
		rect.offsetMin = Vector2.zero;
		Image image = hoverArea.GetComponent<Image>();
		if (image == null)
		{
			return;
		}
		image.color = Color.clear;
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		if (GameStateManager.Instance == null)
		{
			return;
		}
		GameState gameState = GameStateManager.Instance.State;
		if (gameState == null)
		{
			return;
		}
		if (_box == null)
		{
			Build();
		}
		if (_box == null)
		{
			return;
		}
		_text.font = CurrentFont();
		_text.text = BuildText(gameState.obedienceLevel);
		_box.gameObject.SetActive(true);
		_box.SetAsLastSibling();
		LayoutRebuilder.ForceRebuildLayoutImmediate(_box);
		Place();
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (_box != null)
		{
			_box.gameObject.SetActive(false);
		}
	}

	private void OnDisable()
	{
		if (_box != null)
		{
			_box.gameObject.SetActive(false);
		}
	}

	private void OnDestroy()
	{
		if (_box != null)
		{
			UnityEngine.Object.Destroy(_box.gameObject);
		}
	}

	private static int SnapTier(int level)
	{
		if (level > 23)
		{
			return -1;
		}
		if (level > 18)
		{
			return 7;
		}
		if (level > 14)
		{
			return 6;
		}
		if (level > 10)
		{
			return 5;
		}
		if (level > 7)
		{
			return 4;
		}
		if (level > 5)
		{
			return 3;
		}
		return 2;
	}

	private static string BuildText(int level)
	{
		int maxLevel = DataManager.IsDemo ? 20 : 30;
		string title = Format("ui.obedience_hint.level", level);
		if (level >= maxLevel)
		{
			string maxLabel = Key("ui.obedience_hint.max");
			if (maxLabel != null)
			{
				title = title + " " + maxLabel;
			}
		}
		string result = "<color=#" + ColorUtility.ToHtmlStringRGB(TitleColor) + ">" + title + "</color>";
		int tier = SnapTier(level);
		string snapText;
		if (tier < 0)
		{
			snapText = Key("ui.obedience_hint.no_snap");
		}
		else
		{
			snapText = Format("ui.obedience_hint.snap", tier);
		}
		if (snapText != null)
		{
			result = result + "\n" + snapText;
		}
		int nextLevel = level + 1;
		while (nextLevel <= maxLevel)
		{
			int nextTier = SnapTier(nextLevel);
			if (nextTier == tier)
			{
				nextLevel++;
				continue;
			}
			string nextText;
			if (nextTier < 0)
			{
				nextText = Format("ui.obedience_hint.next_no_snap", nextLevel);
			}
			else
			{
				nextText = Format("ui.obedience_hint.next_snap", nextTier, nextLevel);
			}
			if (nextText != null)
			{
				result = result + "\n" + nextText;
			}
			break;
		}
		return result;
	}

	private static string Key(string key)
	{
		string text = LangManager.T(key);
		if (!string.IsNullOrEmpty(text) && !text.StartsWith("["))
		{
			return text;
		}
		return null;
	}

	private static string Format(string key, params object[] args)
	{
		string text = Key(key);
		if (text == null)
		{
			return null;
		}
		return string.Format(text, args);
	}

	private static Font CurrentFont()
	{
		Font font = null;
		if (LangManager.Instance != null && LangManager.Instance.CurrentData != null)
		{
			font = LangManager.Instance.CurrentData.fontAsset;
		}
		if (font != null)
		{
			return font;
		}
		return Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
	}

	private void Build()
	{
		Canvas canvas = GetComponentInParent<Canvas>();
		if (canvas == null)
		{
			return;
		}
		Canvas rootCanvas = canvas.rootCanvas;
		if (rootCanvas == null)
		{
			return;
		}
		Transform root = rootCanvas.transform;
		GameObject boxObject = new GameObject("ObedienceLevelHint", typeof(RectTransform), typeof(Image), typeof(VerticalLayoutGroup), typeof(ContentSizeFitter));
		_box = boxObject.transform as RectTransform;
		if (_box == null)
		{
			return;
		}
		_box.SetParent(root, false);
		Vector2 topLeft = new Vector2(0f, 1f);
		_box.anchorMax = topLeft;
		_box.anchorMin = topLeft;
		_box.pivot = topLeft;
		Image image = boxObject.GetComponent<Image>();
		if (image == null)
		{
			return;
		}
		image.color = BoxColor;
		image.raycastTarget = false;
		VerticalLayoutGroup layout = boxObject.GetComponent<VerticalLayoutGroup>();
		if (layout == null)
		{
			return;
		}
		layout.padding = new RectOffset(14, 14, 14, 14);
		layout.childControlHeight = true;
		layout.childControlWidth = true;
		layout.childForceExpandHeight = false;
		layout.childForceExpandWidth = false;
		ContentSizeFitter fitter = boxObject.GetComponent<ContentSizeFitter>();
		if (fitter == null)
		{
			return;
		}
		fitter.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
		fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
		GameObject textObject = new GameObject("Text", typeof(RectTransform), typeof(Text));
		Transform textTransform = textObject.transform;
		if (textTransform == null)
		{
			return;
		}
		textTransform.SetParent(_box, false);
		_text = textObject.GetComponent<Text>();
		if (_text == null)
		{
			return;
		}
		_text.fontSize = FontSize;
		_text.font = CurrentFont();
		_text.color = LineColor;
		_text.alignment = TextAnchor.MiddleLeft;
		_text.supportRichText = true;
		_text.lineSpacing = 1.15f;
		_text.horizontalOverflow = HorizontalWrapMode.Overflow;
		_text.verticalOverflow = VerticalWrapMode.Overflow;
		boxObject.SetActive(false);
	}

	private void Place()
	{
		RectTransform rect = base.transform as RectTransform;
		if (rect != null)
		{
			Vector3[] corners = new Vector3[4];
			rect.GetWorldCorners(corners);
			_box.position = corners[0];
			Vector2 anchoredPosition = _box.anchoredPosition;
			_box.anchoredPosition = anchoredPosition + new Vector2(Padding, -Gap);
		}
	}

	static ObedienceLevelHint()
	{
		BoxColor = default(Color);
		TitleColor = default(Color);
		LineColor = default(Color);
	}
}

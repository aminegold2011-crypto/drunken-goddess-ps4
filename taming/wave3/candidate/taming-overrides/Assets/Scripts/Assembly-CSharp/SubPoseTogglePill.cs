using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// Reconstructed from the recovered Assembly-CSharp.dll (Cpp2IL-lifted IL +
// ILSpy 11.3.0.10298 decompilation) for tam22 (wave-3 recompile, cluster H).
// Recovered method RVAs:
//   get_ToLower 0xa72ac, get_OwnerVisible 0xa7304, Attach 0xa73b4,
//   Build 0xa74f8, NewChild 0xa84d0, Refresh 0xa86c0,
//   OnRectTransformDimensionsChange 0xa8794, Relayout 0xa87a8,
//   FitRadius 0xa8924, SetOffset 0xa8a78, OnDestroy 0xa8b00,
//   get_Chevron 0xa8b48, SegmentDistance 0xa8d9c, .ctor 0xa8fa4,
//   .cctor 0xa8fb8.
//
// HYPOTHESIS ledger (Cpp2IL dropped operand/field loads at these sites; all
// other literals, calls and control flow below are IL-confirmed):
//   - .cctor: all four static Colors are stored from the uninitialized local 0
//     in the lift; every Color constructor operand was lost. The values below
//     are a HYPOTHESIS using the sibling UI palette (serialized values read
//     from their components in the recovered original MassageRoom.unity scene):
//     FillColor = FaceController.toggleColor (0.16470589, 0.12156863,
//     0.10980392, 0.8509804); BorderColor = ModeRuleHint.borderColor /
//     SelfActions.panelBorderColor (0.3529412, 0.24313726, 0.16862746, 1);
//     TextColor = FaceController.toggleTextColor (0.95686275, 0.85490197,
//     0.72156864, 1); ArrowRed = TargetManager.painColor (1, 0.3019608,
//     0.36862746, 1). None of these palette values are IL-recovered.
//   - get_OwnerVisible: IL checks owner == null -> true, then reads
//     owner.gameObject.activeInHierarchy; the trailing NullReferenceException
//     return path is a decompiler null-guard artifact.
//   - get_Chevron: only the x coordinates (6, 24, 40), the coverage constants
//     (2.6, 0.5, clamp 0..1), RGBA32, 48x30, Clamp, Bilinear, ppu 100 and one
//     color component (1.0f) survive. The pixel position construction, the
//     segment y coordinates (reconstructed as 24 -> 6 -> 24, a downward V with
//     6 px vertical margins), the white RGB / alpha color, the sprite Rect
//     (0, 0, 48, 30) and pivot (0.5, 0.5) are HYPOTHESIS.
//   - Build: transform -> RectTransform cast and lifted null guards normalized;
//     localScale Vector3 (components lost) reconstructed as Vector3.one;
//     leftEdge/centerY reconstructed as anchoredPosition.x - pivot.x*sizeDelta.x
//     and anchoredPosition.y + (0.5f - pivot.y)*sizeDelta.y; pivot reset to
//     Vector2.zero; fill anchors/offsets reset to Vector2.zero; RectOffset
//     fourth arg (bottom, dropped) = 0; mirrored icon scale (-1, 1, 1) (z was
//     dropped, kept 1).
//   - Relayout: the first FitRadius radius loses its rect field load
//     (reconstructed as rect.height * 0.5f, matching the pill border); the
//     anchoredPosition is built from an uninitialized local in the lift and is
//     reconstructed as (leftEdge + offset.x,
//     centerY - rect.height * 0.5f + offset.y), using all three fields and the
//     extra rect fetch that precedes the assignment.
//   - FitRadius: IL reads private Image::m_Sprite directly; the public
//     `image.sprite` getter returns the same field.
//   - SetOffset: IL loses the Vector2 component loads of value - offset
//     (unmanaged-memory note); reconstructed as Vector2 subtraction and
//     sqrMagnitude compared against the exact surviving float constant
//     9.9999994e-11f (0x2EDBE6FE, float 1e-5f * 1e-5f): update when the squared
//     delta is not below the threshold.
//   - SegmentDistance: Vector2 component subtract/multiply loads were typed as
//     object and dropped; reconstructed as the standard closest-point
//     point-to-segment distance returning (float)Math.Sqrt(dx*dx + dy*dy).
//   - Attach: List<T>.Add was inlined by the lift; restored to All.Add(pill).
//   - NewChild: unresolved native-call notes around the params Type[] array are
//     lifted artifacts; the surviving newobj and SetParent(..., false) calls are
//     preserved as new GameObject(name, typeof(RectTransform)).
[RequireComponent(typeof(Image))]
public class SubPoseTogglePill : MonoBehaviour
{
	private static readonly Color FillColor;

	private static readonly Color BorderColor;

	private static readonly Color TextColor;

	private static readonly Color ArrowRed;

	private const float BorderWidth = 1.5f;

	private static Sprite chevron;

	public static readonly List<SubPoseTogglePill> All;

	private string labelKey;

	private Text label;

	private Image border;

	private Image fill;

	private Transform owner;

	private float leftEdge;

	private float centerY;

	private Vector2 offset;

	public bool ToLower
	{
		get
		{
			// The lift prefixes the string equality with a bogus unmanaged-load
			// marker and a tautology; the comparison itself is IL-confirmed.
			return labelKey == "subpose_to_lower";
		}
	}

	public bool OwnerVisible
	{
		get
		{
			// Unity Object equality: a destroyed/missing owner counts as visible.
			if (owner == null)
			{
				return true;
			}
			return owner.gameObject.activeInHierarchy;
		}
	}

	private static Sprite Chevron
	{
		get
		{
			if (chevron == null)
			{
				Texture2D tex = new Texture2D(48, 30, TextureFormat.RGBA32, false);
				tex.wrapMode = TextureWrapMode.Clamp;
				tex.filterMode = FilterMode.Bilinear;
				for (int y = 0; y < 30; y++)
				{
					for (int x = 0; x < 48; x++)
					{
						// HYPOTHESIS: the pixel position construction was dropped
						// in the lift; x/y are the recovered loop counters.
						Vector2 p = new Vector2(x, y);
						// HYPOTHESIS: only the x coordinates 6/24/40 survive as IL
						// constants; the segment y values are lost.
						Vector2 a = new Vector2(6f, 24f);
						Vector2 vertex = new Vector2(24f, 6f);
						Vector2 b = new Vector2(40f, 24f);
						float d1 = SegmentDistance(p, a, vertex);
						float d2 = SegmentDistance(p, vertex, b);
						float minDist = d2 > d1 ? d1 : d2;
						float coverage = 2.6f - minDist;
						float alpha = Mathf.Clamp01(coverage + 0.5f);
						// HYPOTHESIS: only one color component (1.0f) survived;
						// white RGB (tinted by ArrowRed on the Image) and the
						// clamped alpha are reconstructed.
						tex.SetPixel(x, y, new Color(1f, 1f, 1f, alpha));
					}
				}
				tex.Apply();
				// HYPOTHESIS: the Sprite.Create Rect and pivot operands were
				// dropped; full-texture rect and centred pivot are conventional.
				Sprite sprite = Sprite.Create(tex, new Rect(0f, 0f, 48f, 30f), new Vector2(0.5f, 0.5f), 100f);
				chevron = sprite;
				return chevron;
			}
			return chevron;
		}
	}

	public static void Attach(GameObject toggle, string labelKey, Transform hand)
	{
		if (toggle != null && toggle.GetComponent<SubPoseTogglePill>() == null)
		{
			SubPoseTogglePill pill = toggle.AddComponent<SubPoseTogglePill>();
			pill.labelKey = labelKey;
			pill.Build(hand);
			All.Add(pill);
		}
	}

	private void Build(Transform hand)
	{
		RectTransform rt = base.transform as RectTransform;
		if (rt == null)
		{
			return;
		}
		owner = rt.parent;
		if (hand != null && hand.parent != null)
		{
			rt.SetParent(hand.parent, true);
			rt.SetSiblingIndex(hand.GetSiblingIndex() + 1);
			// HYPOTHESIS: Vector3 components dropped in the lift; identity
			// scale is the neutral value for the reparent.
			rt.localScale = Vector3.one;
		}

		// HYPOTHESIS: the lift loses the Vector2 component reads, leaving
		// vector multiply/subtract typed as object. The surviving call order is
		// anchoredPosition, sizeDelta, pivot, then the arithmetic below.
		Vector2 anchored = rt.anchoredPosition;
		Vector2 size = rt.sizeDelta;
		Vector2 pivot = rt.pivot;
		leftEdge = anchored.x - pivot.x * size.x;
		centerY = anchored.y + (0.5f - pivot.y) * size.y;
		// HYPOTHESIS: the pivot store reads an uninitialized Vector2 local (zero).
		rt.pivot = Vector2.zero;

		border = GetComponent<Image>();
		border.sprite = RoundedSprite.Filled;
		border.type = Image.Type.Sliced;
		border.color = BorderColor;
		border.preserveAspect = false;

		GameObject fillGo = NewChild("Fill");
		fill = fillGo.AddComponent<Image>();
		fill.sprite = RoundedSprite.Filled;
		fill.type = Image.Type.Sliced;
		fill.color = FillColor;
		fill.raycastTarget = false;
		fill.gameObject.AddComponent<LayoutElement>().ignoreLayout = true;
		RectTransform fillRt = fill.rectTransform;
		// HYPOTHESIS: anchor/offset stores read an uninitialized Vector2 local
		// (zero).
		fillRt.anchorMin = Vector2.zero;
		fillRt.anchorMax = Vector2.zero;
		fillRt.offsetMin = Vector2.zero;
		fillRt.offsetMax = Vector2.zero;

		HorizontalLayoutGroup layout = base.gameObject.AddComponent<HorizontalLayoutGroup>();
		// HYPOTHESIS: RectOffset(left, right, top, bottom) fourth arg was dropped
		// (uninitialized int local -> 0); 22/26/12 are IL constants.
		layout.padding = new RectOffset(22, 26, 12, 0);
		layout.spacing = 12f;
		layout.childAlignment = TextAnchor.MiddleCenter;
		layout.childControlHeight = true;
		layout.childControlWidth = true;
		layout.childForceExpandHeight = false;
		layout.childForceExpandWidth = false;

		ContentSizeFitter fitter = base.gameObject.AddComponent<ContentSizeFitter>();
		fitter.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
		fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;

		Image icon = NewChild("Icon").AddComponent<Image>();
		icon.sprite = Chevron;
		icon.preserveAspect = true;
		icon.color = ArrowRed;
		icon.raycastTarget = false;
		if (labelKey != "subpose_to_lower")
		{
			// HYPOTHESIS: x = -1 and y = 1 survive; z was dropped and kept at 1
			// so the horizontal mirror does not collapse Z scale.
			icon.rectTransform.localScale = new Vector3(-1f, 1f, 1f);
		}
		LayoutElement iconLayout = icon.gameObject.AddComponent<LayoutElement>();
		iconLayout.preferredWidth = 16f;
		iconLayout.preferredHeight = 10f;

		label = NewChild("Label").AddComponent<Text>();
		label.fontSize = 24;
		label.color = TextColor;
		label.alignment = TextAnchor.MiddleCenter;
		label.horizontalOverflow = HorizontalWrapMode.Overflow;
		label.verticalOverflow = VerticalWrapMode.Overflow;
		label.raycastTarget = false;
		Font font = LanguageManager.GetCurrentFont();
		if (font == null)
		{
			font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		}
		label.font = font;
		label.text = LanguageManager.GetText(labelKey);
		Relayout();
		LanguageManager.OnLanguageChanged += Refresh;
	}

	private GameObject NewChild(string name)
	{
		GameObject go = new GameObject(name, typeof(RectTransform));
		go.transform.SetParent(base.transform, false);
		return go;
	}

	private void Refresh()
	{
		if (label != null)
		{
			Font font = LanguageManager.GetCurrentFont();
			if (font == null)
			{
				font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			}
			label.font = font;
			label.text = LanguageManager.GetText(labelKey);
			Relayout();
		}
	}

	private void OnRectTransformDimensionsChange()
	{
		Relayout();
	}

	private void Relayout()
	{
		if (label == null)
		{
			return;
		}
		RectTransform rt = base.transform as RectTransform;
		if (rt == null)
		{
			return;
		}
		// HYPOTHESIS: the first rect field load was dropped in the lift; the
		// pill border radius follows half the height, matching the inner fill
		// radius (height * 0.5f - BorderWidth) right below.
		FitRadius(border, rt.rect.height * 0.5f);
		FitRadius(fill, rt.rect.height * 0.5f - BorderWidth);
		// HYPOTHESIS: the anchoredPosition operands were dropped (uninitialized
		// Vector2 local). After pivot = (0, 0), the left edge stays at
		// leftEdge + offset.x and the vertically centred pill moves its bottom
		// edge to centerY - half height + offset.y.
		rt.anchoredPosition = new Vector2(leftEdge + offset.x, centerY - rt.rect.height * 0.5f + offset.y);
	}

	private static void FitRadius(Image image, float radius)
	{
		if (image != null && image.sprite != null && radius > 0f)
		{
			Canvas canvas = image.canvas;
			float referencePpu = canvas != null ? canvas.referencePixelsPerUnit : 100f;
			Vector4 spriteBorder = image.sprite.border;
			float spritePpu = image.sprite.pixelsPerUnit;
			image.pixelsPerUnitMultiplier = (spriteBorder.x * referencePpu) / (spritePpu * radius);
		}
	}

	public void SetOffset(Vector2 value)
	{
		// HYPOTHESIS: the lift loses the Vector2 component loads for
		// value - offset (unmanaged-memory note at this+0x54). The surviving
		// arithmetic is delta.x^2 + delta.y^2 against 9.9999994e-11f
		// (0x2EDBE6FE, float 1e-5f * 1e-5f); return early while
		// threshold > sum, else store and relayout.
		Vector2 delta = value - offset;
		if (delta.sqrMagnitude >= 9.9999994e-11f)
		{
			offset = value;
			Relayout();
		}
	}

	private void OnDestroy()
	{
		LanguageManager.OnLanguageChanged -= Refresh;
		All.Remove(this);
	}

	private static float SegmentDistance(Vector2 p, Vector2 a, Vector2 b)
	{
		// HYPOTHESIS: the lift typed Vector2 subtraction/product temporaries as
		// object and dropped their component loads; reconstructed as the
		// standard point-to-segment distance (dot/clamp/lerp/sqrt) whose
		// control flow and Math.Sqrt call are IL-confirmed.
		float abx = b.x - a.x;
		float aby = b.y - a.y;
		float apx = p.x - a.x;
		float apy = p.y - a.y;
		float t = (apx * abx + apy * aby) / (abx * abx + aby * aby);
		if (t < 0f)
		{
			t = 0f;
		}
		else if (t > 1f)
		{
			t = 1f;
		}
		float cx = a.x + abx * t;
		float cy = a.y + aby * t;
		float dx = p.x - cx;
		float dy = p.y - cy;
		return (float)Math.Sqrt(dx * dx + dy * dy);
	}

	static SubPoseTogglePill()
	{
		// HYPOTHESIS: the four static Color loads are all folded to the same
		// uninitialized local 0 in the lift; no Color constructor operands or
		// constants survive. Use the sibling UI palette from the recovered
		// original MassageRoom.unity scene instead of default(Color):
		//   FillColor   <- FaceController.toggleColor (same Face/Body toggle UI)
		//   BorderColor <- ModeRuleHint.borderColor / SelfActions.panelBorderColor
		//   TextColor   <- FaceController.toggleTextColor
		//   ArrowRed    <- TargetManager.painColor (red accent in the HUD palette)
		FillColor = new Color(0.16470589f, 0.12156863f, 0.10980392f, 0.8509804f);
		BorderColor = new Color(0.3529412f, 0.24313726f, 0.16862746f, 1f);
		TextColor = new Color(0.95686275f, 0.85490197f, 0.72156864f, 1f);
		ArrowRed = new Color(1f, 0.3019608f, 0.36862746f, 1f);
		All = new List<SubPoseTogglePill>();
	}
}

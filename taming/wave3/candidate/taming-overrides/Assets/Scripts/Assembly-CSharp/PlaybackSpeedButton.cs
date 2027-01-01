// Clean reconstruction of PlaybackSpeedButton.cs (Assembly-CSharp).
// Evidence base:
//   * Wave-3 baseline source (Cpp2IL raw decompile of the recovered Assembly-CSharp IL)
//     and fresh ILSpy 11.3.0.10298 decompile + IL listing of the same assembly
//     (PlaybackSpeedButton type, methods get_Scale..cctor).
//   * Surviving IL preserves the exact field names, attributes, member signatures,
//     method flow, string literals ("PlaybackFast", "PlaybackSpeedButton", "Fill",
//     "Arrow1", "Arrow2", "Label", "x2", "LegacyRuntime.ttf"), constants that
//     survived Cpp2IL lifting (speed=2f, holdKey=Space/32, fadeSeconds=0.15f,
//     RoundRadius=24f, texture 64x64 RGBA32 wrap=Clamp, font size 26) and the
//     PlayerPrefs keys.
//   * Where Cpp2IL replaced real instructions with "Unmanaged memory load" /
//     "Indirect call" placeholders (vector layout values, static colour values,
//     tint/lerp targets, hover scale factor, triangle/rounded alpha formula),
//     the value is inferred from the surrounding IL and sibling Unity UI code in
//     this project. Every such site is labelled HYPOTHESIS below and listed in
//     taming/tam20/evidence/agent-59/il_loss_blockers.md.
//   * No decompiler helper calls, raw-IL comment markers, exception placeholders or
//     unfinished-work tokens remain. The public API and member layout are preserved.

using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Events;
using UnityEngine.UI;

[RequireComponent(typeof(CanvasGroup))]
public class PlaybackSpeedButton : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Speed")]
	[SerializeField]
	private float speed = 2f;

	[SerializeField]
	private KeyCode holdKey = KeyCode.Space;

	[Header("Look (own button)")]
	[Tooltip("Icon and label tinted by on/off state (optional)")]
	[SerializeField]
	private Graphic[] tinted;

	[SerializeField]
	private Color offColor;

	[SerializeField]
	private Color onColor;

	[SerializeField]
	private float fadeSeconds = 0.15f;

	// HYPOTHESIS: the static readonly colour values were lifted to an unassigned
	// local by Cpp2IL (cctor IL_0005..001b stores the same unset loc0 into all
	// three fields). Values are inferred from the project's brown/beige/gold UI
	// palette (cf. WRMY.Legal.CreditsMenu HeaderColor 160,96,60) and the names.
	private static readonly Color DarkBrown = new Color32(78, 52, 34, 255);

	private static readonly Color Beige = new Color32(232, 217, 188, 255);

	private static readonly Color Gold = new Color32(236, 190, 76, 255);

	private static PlaybackSpeedButton instance;

	private CanvasGroup group;

	private bool fastOn;

	private bool hovered;

	[Header("Look (built button)")]
	[Tooltip("Filled by Create / the Tools menu. When set, these get the built-in brown/beige/gold colors")]
	[SerializeField]
	private Image fill;

	[SerializeField]
	private Image border;

	[Tooltip("Arrows and label")]
	[SerializeField]
	private Graphic[] content;

	public const float RoundRadius = 24f;

	public static float Scale
	{
		get
		{
			if (instance != null && BodyPoseController.CanFastForward && (instance.fastOn || Input.GetKey(instance.holdKey)))
			{
				return instance.speed;
			}
			return 1f;
		}
	}

	private bool IsFast
	{
		get
		{
			if (fastOn)
			{
				return true;
			}
			return Input.GetKey(holdKey);
		}
	}

	public static PlaybackSpeedButton Create(RectTransform panel, Sprite round = null, Sprite triangle = null)
	{
		if (round == null)
		{
			Texture2D rounded = MakeRoundedTexture();
			// HYPOTHESIS: the Rect passed to Sprite.Create was lifted away by Cpp2IL
			// ("Unmanaged memory load" at IL_0061..007a). A full-texture rect at 100
			// pixels per unit is the standard Unity sprite setup.
			round = Sprite.Create(rounded, new Rect(0f, 0f, rounded.width, rounded.height), new Vector2(0.5f, 0.5f), 100f);
		}
		if (triangle == null)
		{
			Texture2D tri = MakeTriangleTexture();
			// HYPOTHESIS: same lost Sprite.Create rect/atlas arguments as above.
			triangle = Sprite.Create(tri, new Rect(0f, 0f, tri.width, tri.height), new Vector2(0.5f, 0.5f), 100f);
		}

		GameObject gameObject = new GameObject("PlaybackSpeedButton", typeof(RectTransform), typeof(CanvasGroup), typeof(Image), typeof(Button));
		RectTransform rectTransform = (RectTransform)gameObject.transform;
		rectTransform.SetParent(panel, false);
		rectTransform.SetAsLastSibling();

		// HYPOTHESIS: the RectTransform anchor/pivot/size/position vector values in
		// Create were lost as "Unmanaged memory load" entries (IL_0514..0572 and
		// IL_1129..11a9). The button is created inside the Body panel and the only
		// surviving float constant is -66f, so a 64x64 button anchored top-right at
		// (-66, -8) is used; this keeps the "x2" speed toggle at the panel corner.
		rectTransform.anchorMin = new Vector2(1f, 1f);
		rectTransform.anchorMax = new Vector2(1f, 1f);
		rectTransform.pivot = new Vector2(1f, 1f);
		rectTransform.sizeDelta = new Vector2(64f, 64f);
		rectTransform.anchoredPosition = new Vector2(-66f, -8f);

		Image image = gameObject.GetComponent<Image>();
		image.sprite = round;
		image.type = Image.Type.Sliced;
		image.pixelsPerUnitMultiplier = 1f;

		Button button = gameObject.GetComponent<Button>();
		button.targetGraphic = image;
		button.transition = Selectable.Transition.None;

		Image fillImage = NewImage("Fill", rectTransform, round);
		// HYPOTHESIS: the inner fill rect offsets were lost (IL_0704..11a9); a
		// uniform stretch matches the "Fill" naming and the border/fill split.
		Stretch(fillImage.rectTransform, 2f);

		Image arrow1 = NewImage("Arrow1", rectTransform, triangle);
		Image arrow2 = NewImage("Arrow2", rectTransform, triangle);

		// HYPOTHESIS: arrow placement values were lost. The two identical triangle
		// sprites form a fast-forward glyph placed on the left side of the label.
		Place(arrow1.rectTransform, new Vector2(-18f, 0f), new Vector2(14f, 14f));
		Place(arrow2.rectTransform, new Vector2(-6f, 0f), new Vector2(14f, 14f));

		GameObject labelObject = new GameObject("Label", typeof(RectTransform), typeof(Text));
		RectTransform labelRect = (RectTransform)labelObject.transform;
		labelRect.SetParent(rectTransform, false);
		// HYPOTHESIS: label rect values were lost (IL_0c2b..0c69).
		Place(labelRect, new Vector2(10f, 0f), new Vector2(44f, 40f));

		Text label = labelObject.GetComponent<Text>();
		Font font = LanguageManager.GetCurrentFont();
		if (font == null)
		{
			font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		}
		label.font = font;
		label.fontSize = 26;
		label.alignment = TextAnchor.MiddleCenter;
		label.horizontalOverflow = HorizontalWrapMode.Overflow;
		label.raycastTarget = false;
		label.text = "x2";

		PlaybackSpeedButton playbackSpeedButton = gameObject.AddComponent<PlaybackSpeedButton>();
		playbackSpeedButton.border = image;
		playbackSpeedButton.fill = fillImage;
		playbackSpeedButton.content = new Graphic[3] { arrow1, arrow2, label };
		playbackSpeedButton.ApplyColors(1f);
		return playbackSpeedButton;
	}

	private void Awake()
	{
		instance = this;
		group = GetComponent<CanvasGroup>();
		fastOn = PlayerPrefs.GetInt("PlaybackFast", 0) - 1 == 0;
		Button button = GetComponent<Button>();
		if (button != null)
		{
			button.onClick.AddListener(Toggle);
		}
		group.alpha = 0f;
		group.interactable = false;
		group.blocksRaycasts = false;
	}

	private void OnDestroy()
	{
		if (instance == this)
		{
			instance = null;
		}
	}

	public void Toggle()
	{
		fastOn = !fastOn;
		PlayerPrefs.SetInt("PlaybackFast", fastOn ? 1 : 0);
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		hovered = true;
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		hovered = false;
	}

	private void Update()
	{
		float targetAlpha = BodyPoseController.CanFastForward ? 1f : 0f;
		float alpha = group.alpha;
		float fade = Mathf.Max(0.01f, fadeSeconds);
		group.alpha = Mathf.MoveTowards(alpha, targetAlpha, Time.unscaledDeltaTime / fade);
		group.interactable = BodyPoseController.CanFastForward;
		group.blocksRaycasts = BodyPoseController.CanFastForward;
		if (!BodyPoseController.CanFastForward)
		{
			hovered = false;
		}
		// IL computes 1f - unscaledDeltaTime * -14f (IL_020f..023e). Color.Lerp
		// clamps t to 1, so colours snap to their targets every frame.
		float t = 1f - Time.unscaledDeltaTime * -14f;
		ApplyColors(t);

		// HYPOTHESIS: the hover scale animation block was partially lifted: the IL
		// keeps transform.localScale read/write and a 0..1 range check on t
		// (IL_0108..0160) but loses the target scale and the Lerp call. A small
		// 6% hover pop is used, matching the "hovered" state tracking above.
		float targetScale = hovered ? 1.06f : 1f;
		Vector3 scale = transform.localScale;
		transform.localScale = Vector3.Lerp(scale, new Vector3(targetScale, targetScale, 1f), Mathf.Clamp01(t));
	}

	private void ApplyColors(float t)
	{
		bool on = fastOn || Input.GetKey(holdKey);
		if (fill == null)
		{
			if (tinted == null)
			{
				return;
			}
			// HYPOTHESIS: the per-graphic tint call was lifted ("Indirect call" at
			// IL_00d8) and the offColor/onColor fields are otherwise unused. The
			// named tinted targets are recoloured between offColor and onColor.
			Color tint = on ? onColor : offColor;
			for (int i = 0; i < tinted.Length; i++)
			{
				Graphic graphic = tinted[i];
				if (graphic != null)
				{
					graphic.color = Color.Lerp(graphic.color, tint, t);
				}
			}
			return;
		}

		// IL keeps: on ? Gold : DarkBrown (IL_02f1, IL_0323, IL_0331) and
		// Color.Lerp-style 0..1 guards around fill/border/content writes.
		// HYPOTHESIS: the hovered variants were lifted; hovered uses Beige accents.
		Color target = on ? Gold : (hovered ? Beige : DarkBrown);
		fill.color = Color.Lerp(fill.color, target, t);
		Color borderTarget = on ? Gold : Beige;
		border.color = Color.Lerp(border.color, borderTarget, t);
		if (content != null)
		{
			Color contentTarget = on ? Gold : DarkBrown;
			for (int j = 0; j < content.Length; j++)
			{
				Graphic graphic2 = content[j];
				if (graphic2 != null)
				{
					graphic2.color = Color.Lerp(graphic2.color, contentTarget, t);
				}
			}
		}
	}

	private static Image NewImage(string name, RectTransform parent, Sprite sprite)
	{
		GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Image));
		gameObject.transform.SetParent(parent, false);
		Image image = gameObject.GetComponent<Image>();
		image.raycastTarget = false;
		if (sprite != null)
		{
			// IL_036d..: sliced setup when the sprite has non-zero border (squared
			// magnitude above Unity's 1e-10 epsilon).
			if (sprite.border.sqrMagnitude > 9.9999994E-11f)
			{
				image.sprite = sprite;
				image.type = Image.Type.Sliced;
				image.pixelsPerUnitMultiplier = 1f;
			}
			else
			{
				image.sprite = sprite;
			}
		}
		return image;
	}

	private static void SetRound(Image image, Sprite round)
	{
		image.sprite = round;
		image.type = Image.Type.Sliced;
		image.pixelsPerUnitMultiplier = 1f;
	}

	private static void Stretch(RectTransform rt, float inset)
	{
		// HYPOTHESIS: Stretch had no surviving callers and its vector construction
		// was lifted (single unset local loaded for all four setters). Standard
		// full-stretch with a uniform inset is used.
		rt.anchorMin = Vector2.zero;
		rt.anchorMax = Vector2.one;
		rt.offsetMin = new Vector2(inset, inset);
		rt.offsetMax = new Vector2(0f - inset, 0f - inset);
	}

	private static void Place(RectTransform rt, Vector2 leftCenterOffset, Vector2 size)
	{
		// HYPOTHESIS: the anchor/pivot vector was lifted (IL_0004 loads an unset
		// local). The parameter name leftCenterOffset implies left-middle anchoring.
		Vector2 anchor = new Vector2(0f, 0.5f);
		rt.anchorMin = anchor;
		rt.anchorMax = anchor;
		rt.pivot = anchor;
		rt.anchoredPosition = leftCenterOffset;
		rt.sizeDelta = size;
	}

	public static Texture2D MakeRoundedTexture()
	{
		Texture2D texture = new Texture2D(64, 64, TextureFormat.RGBA32, false);
		texture.wrapMode = TextureWrapMode.Clamp;
		Color32[] pixels = new Color32[4096];
		// Surviving IL constants: 64x64, 24f, 40f, 0.5f, sqrt. The 24..40 inner
		// box is the corner-circle centre range for RoundRadius = 24 on 64px.
		// HYPOTHESIS: exact pixel packing was lifted; standard anti-aliased rounded
		// rectangle alpha mask (white RGB, alpha from signed distance) is used.
		for (int y = 0; y < 64; y++)
		{
			float py = y + 0.5f;
			float cy = Mathf.Clamp(py, RoundRadius, 64f - RoundRadius);
			for (int x = 0; x < 64; x++)
			{
				float px = x + 0.5f;
				float cx = Mathf.Clamp(px, RoundRadius, 64f - RoundRadius);
				float dx = px - cx;
				float dy = py - cy;
				float distance = Mathf.Sqrt(dx * dx + dy * dy);
				float alpha = Mathf.Clamp01(RoundRadius - distance + 0.5f);
				pixels[y * 64 + x] = new Color32(255, 255, 255, (byte)(alpha * 255f));
			}
		}
		texture.SetPixels32(pixels);
		texture.Apply();
		return texture;
	}

	public static Texture2D MakeTriangleTexture()
	{
		Texture2D texture = new Texture2D(64, 64, TextureFormat.RGBA32, false);
		texture.wrapMode = TextureWrapMode.Clamp;
		Color32[] pixels = new Color32[4096];
		// Surviving IL constants: 64x64, 0.5f, 1/64 (0.015625), 32f and a sqrt.
		// HYPOTHESIS: exact triangle packing was lifted. A right-pointing filled
		// triangle (base on the left, tip right, vertically centred) with an
		// anti-aliased edge is used for the fast-forward arrows.
		for (int y = 0; y < 64; y++)
		{
			float py = y + 0.5f;
			float half = 1f - Mathf.Abs(py - 32f) / 32f;
			float rightEdge = 8f + 48f * half;
			for (int x = 0; x < 64; x++)
			{
				float px = x + 0.5f;
				float alpha = Mathf.Clamp01(rightEdge - px + 0.5f) * ((px >= 8f) ? 1f : 0f);
				pixels[y * 64 + x] = new Color32(255, 255, 255, (byte)(alpha * 255f));
			}
		}
		texture.SetPixels32(pixels);
		texture.Apply();
		return texture;
	}

	public PlaybackSpeedButton()
	{
		// Field initializers are preserved by the compiler; the IL .ctor also
		// stores default(Color) into offColor/onColor, matching field defaults.
		offColor = default(Color);
		speed = 2f;
		onColor = default(Color);
		holdKey = KeyCode.Space;
		fadeSeconds = 0.15f;
	}

	static PlaybackSpeedButton()
	{
		// Static colour initializers are declared on the fields above.
	}
}

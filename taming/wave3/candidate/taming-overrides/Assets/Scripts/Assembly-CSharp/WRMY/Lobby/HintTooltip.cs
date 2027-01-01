using System;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	/// <summary>
	/// Runtime-created modal tooltip shown near the mouse cursor.
	/// Reconstructed from the recovered managed-assembly IL (tam11 evidence):
	/// RVA 0x179d88 Show, 0x179fd0 Follow, 0x17b618 Rounded, 0x17b92c .cctor.
	/// The .cctor lost both Color constructor argument lists in the recovered IL;
	/// Ink matches the Ink palette constant used by the tam02-reconstructed sibling
	/// WRMY/Lobby/XwitterPage.cs (whose own .cctor colors are lost in raw IL, so this
	/// is sibling-override corroboration only, not IL-byte proof), while Bg is an
	/// explicitly uncorroborated reconstruction (see reports/taming/tam11.md,
	/// unrecovered-constants ledger).
	/// </summary>
	public class HintTooltip : MonoBehaviour
	{
		private const int SortingOrder = 20;

		private const int FontSize = 26;

		private const float PadX = 18f;

		private const float PadY = 10f;

		// Recovered from the .cctor IL immediates:
		//   ldc.i4 1102053376 (0x41B00000 = 22f) stored into CursorOffset
		//   ldc.i8 3251634176 (0xC1D00000 = -26f) paired as the second component.
		private static readonly Vector2 CursorOffset;

		// NOTE: The Color ctor arguments for Bg/Ink were lost in the recovered
		// assembly (.cctor RVA 0x17b92c: "ldloc 2; stsfld Bg" where the Color
		// local was never constructed; no Color ldc.r4 survives in the file).
		// - Ink = (0.95, 0.96, 0.97, 1): matches the static Ink palette constant in
		//   the tam02-reconstructed sibling WRMY/Lobby/XwitterPage.cs (its own .cctor
		//   colors are also lost in raw IL; corroboration is sibling-override only).
		// - Bg = (0.10, 0.08, 0.07, 0.92): UNRECOVERED and uncorroborated - an
		//   arbitrary placeholder palette value, NOT an IL-recovered constant.
		// Documented in reports/taming/tam11.md (unrecovered-constants ledger).
		private static readonly Color Bg;

		private static readonly Color Ink;

		private static HintTooltip _instance;

		private RectTransform _canvasRt;

		private RectTransform _box;

		private Text _text;

		private static Sprite _rounded;

		public static void Show(string message)
		{
			if (string.IsNullOrEmpty(message))
			{
				return;
			}
			if (_instance == null)
			{
				Create();
			}
			Font font;
			if (DataManager.instance != null)
			{
				font = DataManager.instance.GetCurrentFont();
			}
			else
			{
				font = _instance._text.font;
			}
			_instance._text.font = font;
			_instance._text.text = message;
			float preferredWidth = _instance._text.preferredWidth;
			float preferredHeight = _instance._text.preferredHeight;
			_instance._box.sizeDelta = new Vector2(preferredWidth + PadX * 2f, preferredHeight + PadY * 2f);
			_instance.gameObject.SetActive(true);
			_instance.Follow();
		}

		public static void Hide()
		{
			if (_instance != null)
			{
				_instance.gameObject.SetActive(false);
			}
		}

		private void Update()
		{
			Follow();
		}

		private void Follow()
		{
			Vector2 localPoint;
			if (!RectTransformUtility.ScreenPointToLocalPointInRectangle(_canvasRt, Input.mousePosition, null, out localPoint))
			{
				return;
			}
			Rect rect = _canvasRt.rect;
			Vector2 size = _box.sizeDelta;
			Vector2 pos = localPoint + CursorOffset;
			if (pos.x + size.x > rect.xMax)
			{
				pos.x = localPoint.x - CursorOffset.x - size.x;
			}
			if (pos.y - size.y < rect.yMin)
			{
				pos.y = localPoint.y - CursorOffset.y - size.y;
			}
			pos.x = Mathf.Clamp(pos.x, rect.xMin, rect.xMax - size.x);
			pos.y = Mathf.Clamp(pos.y, rect.yMin + size.y, rect.yMax);
			_box.anchoredPosition = pos;
		}

		private static void Create()
		{
			GameObject root = new GameObject("HintTooltip", typeof(Canvas), typeof(CanvasScaler));
			Canvas canvas = root.GetComponent<Canvas>();
			canvas.renderMode = RenderMode.ScreenSpaceOverlay;
			canvas.sortingOrder = SortingOrder;
			CanvasScaler scaler = root.GetComponent<CanvasScaler>();
			scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
			scaler.referenceResolution = new Vector2(1920f, 1080f);
			scaler.matchWidthOrHeight = 0.5f;

			_instance = root.AddComponent<HintTooltip>();
			_instance._canvasRt = (RectTransform)root.transform;

			GameObject boxGo = new GameObject("Box", typeof(RectTransform), typeof(Image));
			_instance._box = (RectTransform)boxGo.transform;
			_instance._box.SetParent(root.transform, false);
			_instance._box.anchorMin = new Vector2(0.5f, 0.5f);
			_instance._box.anchorMax = new Vector2(0.5f, 0.5f);
			_instance._box.pivot = new Vector2(0f, 1f);

			Image image = boxGo.GetComponent<Image>();
			image.sprite = Rounded();
			image.type = Image.Type.Sliced;
			image.color = Bg;
			image.raycastTarget = false;

			GameObject textGo = new GameObject("Text", typeof(RectTransform), typeof(Text));
			RectTransform textRt = (RectTransform)textGo.transform;
			textRt.SetParent(boxGo.transform, false);
			textRt.anchorMin = Vector2.zero;
			textRt.anchorMax = Vector2.one;
			textRt.offsetMax = Vector2.zero;
			textRt.offsetMin = Vector2.zero;

			Text text = textGo.GetComponent<Text>();
			text.font = ((DataManager.instance != null) ? DataManager.instance.GetCurrentFont() : Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf"));
			text.fontSize = FontSize;
			text.color = Ink;
			text.alignment = TextAnchor.MiddleCenter;
			text.horizontalOverflow = HorizontalWrapMode.Overflow;
			text.verticalOverflow = VerticalWrapMode.Overflow;
			text.raycastTarget = false;
			_instance._text = text;

			root.SetActive(false);
		}

		private static Sprite Rounded()
		{
			if (_rounded == null)
			{
				Texture2D texture = new Texture2D(32, 32, TextureFormat.RGBA32, false);
				texture.wrapMode = TextureWrapMode.Clamp;
				Color32[] pixels = new Color32[1024];
				int row = 0;
				for (int y = 0; y < 32; y++)
				{
					float py = (float)y + 0.5f;
					for (int x = 0; x < 32; x++)
					{
						float px = (float)x + 0.5f;
						float cx = Mathf.Clamp(px, 10f, 22f);
						float cy = Mathf.Clamp(py, 10f, 22f);
						float dx = px - cx;
						float dy = py - cy;
						float dist = Mathf.Sqrt(dx * dx + dy * dy);
						float alpha = Mathf.Clamp01(10f - dist + 0.5f);
						pixels[row + x] = new Color32(byte.MaxValue, byte.MaxValue, byte.MaxValue, (byte)(alpha * 255f));
					}
					row += 32;
				}
				texture.SetPixels32(pixels);
				texture.Apply();
				_rounded = Sprite.Create(texture, new Rect(0f, 0f, 32f, 32f), new Vector2(0.5f, 0.5f), 100f, 0u, SpriteMeshType.FullRect, Vector4.zero);
			}
			return _rounded;
		}

		static HintTooltip()
		{
			CursorOffset = new Vector2(22f, -26f);
			Bg = new Color(0.10f, 0.08f, 0.07f, 0.92f);
			Ink = new Color(0.95f, 0.96f, 0.97f, 1f);
		}
	}
}

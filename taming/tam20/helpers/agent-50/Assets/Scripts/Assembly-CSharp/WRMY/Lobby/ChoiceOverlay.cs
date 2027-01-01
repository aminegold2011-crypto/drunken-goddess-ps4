// Clean reconstruction of WRMY/Lobby/ChoiceOverlay.cs (Assembly-CSharp).
// Evidence base:
//   * Wave-3 baseline source (Cpp2IL raw decompile of the recovered Assembly-CSharp IL)
//     and fresh ILSpy 11.3.0.10298 IL listing of the same assembly.
//   * Show/Pick/Fade/Stretch and the static constructor were reconstructed from the
//     lifted IL (method RVAs 0x151754 .. 0x153ba4). Where the lifted IL lost an
//     operand, call target or metadata constant (Cpp2IL lifter artifacts), the value
//     is inferred from the surrounding IL, the surviving constants and sibling Unity
//     code in this project. Every such site is labelled HYPOTHESIS below and listed
//     in taming/tam20/evidence/agent-50/il_loss_blockers.md + blockers.json.
//   * No decompiler helper calls, raw-IL comment markers, exception placeholders or
//     unfinished-work tokens remain in this file. The public API, fields, constants
//     and all IL-recovered code paths are kept.

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class ChoiceOverlay : MonoBehaviour
	{
		private const float RowHeight = 90f;

		private const float RowWidth = 810f;

		private const float Gap = 26f;

		private const float FadeTime = 0.18f;

		private const float RowsCenterY = -60f;

		private const float TitleGap = 46f;

		// HYPOTHESIS: the static constructor's Color constants were lifted as zeroed
		// def-use locals (TextColor, DisabledTextColor = empty Color local; DisabledRowColor
		// = zeroed native int). The values below are plausible defaults for a dark
		// translucent row overlay with light text; the IL preserves no channel values.
		private static readonly Color TextColor = new Color(1f, 1f, 1f, 1f);

		private static readonly Color DisabledRowColor = new Color(0.5f, 0.5f, 0.5f, 1f);

		private static readonly Color DisabledTextColor = new Color(0.55f, 0.55f, 0.55f, 1f);

		private Action<int> _onPick;

		private bool _picked;

		private CanvasGroup _group;

		public static ChoiceOverlay Show(Transform layer, Sprite rowSprite, Font font, IList<string> labels, Action<int> onPick, string title = null, IList<bool> enabled = null)
		{
			Type[] components = new Type[2]
			{
				typeof(RectTransform),
				typeof(CanvasGroup)
			};
			GameObject go = new GameObject("ChoiceOverlay", components);
			RectTransform rt = (RectTransform)go.transform;
			rt.SetParent(layer, false);
			rt.SetAsLastSibling();
			Canvas canvas = layer.GetComponentInParent<Canvas>();
			RectTransform root = null;
			if (canvas != null)
			{
				Canvas rootCanvas = canvas.rootCanvas;
				if (rootCanvas != null)
				{
					root = rootCanvas.transform as RectTransform;
				}
			}
			// HYPOTHESIS: the pivot/anchor Vector2 constant and the fallback sizeDelta
			// were erased from the lifted IL (only the 1080f literal survives). A centred
			// pivot/anchor pair is required for the anchoredPosition layout used below.
			Vector2 center = new Vector2(0.5f, 0.5f);
			rt.pivot = center;
			rt.anchorMax = center;
			rt.anchorMin = center;
			if (root != null)
			{
				rt.position = root.position;
				rt.sizeDelta = root.rect.size;
			}
			else
			{
				rt.sizeDelta = new Vector2(1080f, 1080f);
			}
			ChoiceOverlay overlay = go.AddComponent<ChoiceOverlay>();
			// HYPOTHESIS: the lifted IL keeps only a discarded "ldc.i4.0; conv.i; pop"
			// artifact between AddComponent and the CanvasGroup assignment (the onPick
			// argument is otherwise unused and _onPick would never be set). The original
			// assignment is reconstructed from the parameter, the field and its consumer.
			overlay._onPick = onPick;
			overlay._group = go.GetComponent<CanvasGroup>();
			overlay._group.alpha = 0f;

			Type[] dimComponents = new Type[2]
			{
				typeof(RectTransform),
				typeof(Image)
			};
			GameObject dimGo = new GameObject("Dim", dimComponents);
			RectTransform dimRect = (RectTransform)dimGo.transform;
			dimRect.SetParent(rt, false);
			Stretch(dimRect);
			Image dimImage = dimGo.GetComponent<Image>();
			// HYPOTHESIS: the Dim Image color was an erased Color local.
			dimImage.color = new Color(0f, 0f, 0f, 0.6f);

			if (font == null)
			{
				font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			}
			int count = labels.Count;
			// IL survives exactly: rowsHeight = count * 90, gapsHeight = (count - 1) * 26,
			// rowsBase = (gapsHeight + rowsHeight) * 0.5 + (-60f).
			float rowsHeight = (float)count * RowHeight;
			float gapsHeight = (float)(count - 1) * Gap;
			float blockHeight = gapsHeight + rowsHeight;
			float rowsBase = blockHeight * 0.5f + RowsCenterY;

			if (!string.IsNullOrEmpty(title))
			{
				Type[] titleComponents = new Type[3]
				{
					typeof(RectTransform),
					typeof(Text),
					typeof(Shadow)
				};
				GameObject titleGo = new GameObject("Title", titleComponents);
				RectTransform titleRect = (RectTransform)titleGo.transform;
				titleRect.SetParent(rt, false);
				// HYPOTHESIS: title pivot/anchors, sizeDelta, second anchoredPosition
				// component and colors were erased Color/Vector2 locals.
				titleRect.pivot = center;
				titleRect.anchorMax = center;
				titleRect.anchorMin = center;
				titleRect.sizeDelta = new Vector2(RowWidth, 70f);
				titleRect.anchoredPosition = new Vector2(rowsBase + TitleGap + 35f, 0f);
				Text titleText = titleGo.GetComponent<Text>();
				titleText.text = title;
				titleText.font = font;
				titleText.fontSize = 44;
				// HYPOTHESIS: the title text color was an erased Color local (no static
				// field or constant survives for it in the lifted IL).
				titleText.color = new Color(1f, 0.96f, 0.88f, 1f);
				titleText.alignment = TextAnchor.MiddleCenter;
				titleText.raycastTarget = false;
				Shadow titleShadow = titleGo.GetComponent<Shadow>();
				// HYPOTHESIS: the shadow color was an erased Color local.
				titleShadow.effectColor = new Color(0f, 0f, 0f, 0.8f);
				// HYPOTHESIS: IL keeps the -2f literal for the vertical effect distance
				// and loses the horizontal one; (2, -2) is the conventional drop shadow offset.
				titleShadow.effectDistance = new Vector2(2f, -2f);
			}

			for (int i = 0; i < labels.Count; i++)
			{
				bool rowEnabled = enabled == null || i >= enabled.Count || enabled[i];
				string rowName = "Choice" + i;
				Type[] rowComponents = new Type[3]
				{
					typeof(RectTransform),
					typeof(Image),
					typeof(Button)
				};
				GameObject rowGo = new GameObject(rowName, rowComponents);
				RectTransform rowRect = (RectTransform)rowGo.transform;
				rowRect.SetParent(rt, false);
				// HYPOTHESIS: row pivot/anchors, sizeDelta and anchoredPosition x were
				// erased vector/float operands; the y formula is recovered exactly from
				// the surviving 45f / 116f literals and the rowsBase local.
				rowRect.pivot = center;
				rowRect.anchorMax = center;
				rowRect.anchorMin = center;
				rowRect.sizeDelta = new Vector2(RowWidth, RowHeight);
				float rowTop = rowsBase - 45f;
				float rowStep = (float)i * (RowHeight + Gap);
				rowRect.anchoredPosition = new Vector2(0f, rowTop - rowStep);
				Image rowImage = rowGo.GetComponent<Image>();
				rowImage.sprite = rowSprite;
				if (rowSprite == null)
				{
					// HYPOTHESIS: the fallback row color was an erased Color local
					// (only reached when rowSprite is a simulated null).
					rowImage.color = new Color(0.16f, 0.16f, 0.2f, 0.92f);
				}
				if (!rowEnabled)
				{
					Color c = rowImage.color;
					// HYPOTHESIS: IL multiplies the row color channels using the erased
					// static DisabledRowColor channels (component-wise tint; the actual
					// channel values are lost and set as a labelled constant above).
					rowImage.color = new Color(c.r * DisabledRowColor.r, c.g * DisabledRowColor.g, c.b * DisabledRowColor.b, c.a * DisabledRowColor.a);
				}
				Button rowButton = rowGo.GetComponent<Button>();
				// HYPOTHESIS: the ColorBlock's five colors and colorMultiplier were
				// zeroed by the lifter; the surviving float bits 1034147594 = 0.08f are
				// used for fadeDuration.
				ColorBlock colors = new ColorBlock
				{
					normalColor = Color.white,
					highlightedColor = new Color(1f, 0.96f, 0.88f, 1f),
					pressedColor = new Color(0.82f, 0.82f, 0.82f, 1f),
					selectedColor = Color.white,
					disabledColor = new Color(0.5f, 0.5f, 0.5f, 0.6f),
					colorMultiplier = 1f,
					fadeDuration = 0.08f
				};
				rowButton.colors = colors;
				if (!rowEnabled)
				{
					rowButton.interactable = false;
				}
				else
				{
					int index = i;
					// The compiler-generated click handler inlines the same guard and
					// fade sequence as Pick(int) (see the Show display class in the IL).
					rowButton.onClick.AddListener(delegate
					{
						if (overlay._picked)
						{
							return;
						}
						overlay._picked = true;
						overlay._group.interactable = false;
						overlay.StartCoroutine(overlay.Fade(0f, delegate
						{
							UnityEngine.Object.Destroy(overlay.gameObject);
							overlay._onPick?.Invoke(index);
						}));
					});
					rowGo.AddComponent<ChoiceRowHover>();
				}

				Type[] textComponents = new Type[2]
				{
					typeof(RectTransform),
					typeof(Text)
				};
				GameObject textGo = new GameObject("Text", textComponents);
				RectTransform textRect = (RectTransform)textGo.transform;
				textRect.SetParent(rowRect, false);
				Stretch(textRect);
				Text rowText = textGo.GetComponent<Text>();
				rowText.text = labels[i];
				rowText.font = font;
				rowText.fontSize = 36;
				rowText.color = rowEnabled ? TextColor : DisabledTextColor;
				rowText.alignment = TextAnchor.MiddleCenter;
				rowText.raycastTarget = false;
			}

			overlay.StartCoroutine(overlay.Fade(1f, null));
			return overlay;
		}

		private void Pick(int index)
		{
			if (_picked)
			{
				return;
			}
			_picked = true;
			_group.interactable = false;
			StartCoroutine(Fade(0f, delegate
			{
				UnityEngine.Object.Destroy(gameObject);
				_onPick?.Invoke(index);
			}));
		}

		private IEnumerator Fade(float target, Action done)
		{
			if (this != null && _group != null)
			{
				float from = _group.alpha;
				float t = 0f;
				while (t < FadeTime)
				{
					float num = Mathf.Clamp01(t / FadeTime);
					_group.alpha = (target - from) * num + from;
					yield return null;
					t += Time.unscaledDeltaTime;
				}
				_group.alpha = target;
				if (done != null)
				{
					done();
				}
			}
		}

		private static void Stretch(RectTransform rt)
		{
			// HYPOTHESIS: all four corner vectors were lifted from a single erased
			// Vector2 local. Zero/one/zero/zero is the standard full-stretch setup and
			// matches the Dim and row-label usage (the call is between SetParent and
			// the component lookups in both places).
			rt.anchorMin = Vector2.zero;
			rt.anchorMax = Vector2.one;
			rt.offsetMax = Vector2.zero;
			rt.offsetMin = Vector2.zero;
		}
	}
}

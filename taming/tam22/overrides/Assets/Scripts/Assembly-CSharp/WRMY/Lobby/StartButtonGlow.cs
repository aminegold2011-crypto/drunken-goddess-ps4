using System;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp IL (ilspycmd -il dump of
	// WRMY.Lobby.StartButtonGlow, RVA 0x19e8b8..0x1a015c) plus the ILSpy C#
	// decompilation. Every method below exists in the recovered IL; blocks where
	// the Cpp2IL lift lost a value (struct literals, Mathf calls) are marked
	// HYPOTHESIS with the reasoning inline.
	[DisallowMultipleComponent]
	public class StartButtonGlow : MonoBehaviour
	{
		[Tooltip("Seconds for one bright-dim breath")]
		public float pulsePeriod = 1.6f;

		[Tooltip("Strongest white overlay (0-1). Keep it low: it should be a hint, not a flash")]
		[Range(0f, 1f)]
		public float pulseAlpha = 0.22f;

		[Tooltip("Seconds the light band takes to cross the button")]
		public float shineTime = 0.75f;

		[Tooltip("Seconds between two light bands")]
		public float shineGap = 1.9f;

		[Range(0f, 1f)]
		public float shineAlpha = 0.5f;

		[Tooltip("Light band width, relative to the button height")]
		public float shineWidth = 0.45f;

		public float shineAngle = 20f;

		private Image _pulse;

		private Image _shineBand;

		private RectTransform _shineRoot;

		private float _t;

		private static Sprite _bandSprite;

		public static void SetOn(Button button, bool on)
		{
			if (!(button != null))
			{
				return;
			}
			StartButtonGlow startButtonGlow = button.GetComponent<StartButtonGlow>();
			if (on)
			{
				if (startButtonGlow == null)
				{
					startButtonGlow = button.gameObject.AddComponent<StartButtonGlow>();
				}
			}
			else if (startButtonGlow != null)
			{
				UnityEngine.Object.Destroy(startButtonGlow);
			}
		}

		private void Start()
		{
			Image component = GetComponent<Image>();
			Transform transform = base.transform;
			_pulse = MakeImage("StartGlow_Pulse", transform);
			CopyShape(component, _pulse);
			// HYPOTHESIS: the IL loads a constant Color before set_color; it is
			// lost by the lift (unmanaged literal). The overlay must start
			// invisible so the pulse only appears through Update.
			_pulse.color = new Color(1f, 1f, 1f, 0f);
			Image image = MakeImage("StartGlow_Shine", transform);
			CopyShape(component, image);
			// HYPOTHESIS: same lost constant Color as the pulse overlay above.
			image.color = new Color(1f, 1f, 1f, 0f);
			Mask mask = image.gameObject.AddComponent<Mask>();
			if (mask != null)
			{
				mask.showMaskGraphic = false;
				Transform transform2 = image.transform;
				if (transform2 != null)
				{
					_shineRoot = (RectTransform)transform2;
				}
			}
			if (_shineRoot != null)
			{
				_shineBand = MakeImage("Band", _shineRoot);
				if (_shineBand != null)
				{
					_shineBand.sprite = BandSprite();
					RectTransform rectTransform = (RectTransform)_shineBand.transform;
					// HYPOTHESIS: the three Vector2 struct literals are lost by
					// the lift (all read back as default). A centred pivot and
					// centred anchors let Update slide the band by x position.
					Vector2 center = new Vector2(0.5f, 0.5f);
					rectTransform.pivot = center;
					rectTransform.anchorMax = center;
					rectTransform.anchorMin = center;
					// HYPOTHESIS: IL confirms "-shineAngle" (the sign flip is
					// encoded through the 0x80000000 mask constant) and a
					// Quaternion.Euler-style conversion; axis order is inferred.
					rectTransform.localRotation = Quaternion.Euler(0f, 0f, 0f - shineAngle);
					_shineBand.color = new Color(1f, 1f, 1f, 0f);
					image.transform.SetSiblingIndex(0);
					_pulse.transform.SetSiblingIndex(0);
				}
			}
		}

		private void Update()
		{
			if (!(_pulse != null))
			{
				return;
			}
			_t += Time.unscaledDeltaTime;
			// IL: 0.1 > pulsePeriod ? 0.1 : pulsePeriod (clamped divisor).
			float period = ((0.1f > pulsePeriod) ? 0.1f : pulsePeriod);
			// IL: phase = _t / period; num = phase * PI; angle = num + num;
			// missing native call at 0x1803B2F30 = Mathf.Cos (paired with the
			// Mathf.Sin call at 0x1803B1560 in ObjectSpin / OpeningCuts);
			// alpha = (0.5 - 0.5 * cos(2 * PI * phase)) * pulseAlpha.
			// HYPOTHESIS: Cos vs Sin confirmed by pairing in other call sites.
			float wave = Mathf.Cos(_t / period * Mathf.PI * 2f);
			float pulse = (0.5f - 0.5f * wave) * pulseAlpha;
			_pulse.color = new Color(1f, 1f, 1f, pulse);
			if (_shineRoot == null)
			{
				return;
			}
			Rect rect = _shineRoot.rect;
			if (_shineBand == null)
			{
				return;
			}
			RectTransform bandRect = (RectTransform)_shineBand.transform;
			// HYPOTHESIS (IL values confirmed, component mapping inferred):
			// num13 = height * shineWidth; band size = (bandWidth, 1.5 * bandWidth).
			float bandWidth = rect.height * shineWidth;
			bandRect.sizeDelta = new Vector2(bandWidth, bandWidth * 1.5f);
			// IL: cycle = shineGap + shineTime; divisor = max(0.01, shineTime);
			// the missing native call at 0x1803B3B70 consumes the cycle and
			// wraps _t -> Mathf.Repeat(_t, cycle), then divides by shineTime.
			float cycle = shineGap + shineTime;
			float divisor = ((0.01f > shineTime) ? 0.01f : shineTime);
			float progress = Mathf.Repeat(_t, cycle) / divisor;
			if (1f < progress)
			{
				// Rest phase between two sweeps: band fully transparent.
				if (_shineBand != null)
				{
					_shineBand.color = new Color(1f, 1f, 1f, 0f);
				}
			}
			else
			{
				// IL: smoothstep u*u*(3 - 2*u) from clamped progress.
				float u = Mathf.Clamp01(progress);
				float smooth = u * u * (3f - 2f * u);
				// IL: num17 = bandWidth * 1.5; num18 = width * 0.5;
				// num19 = num18 + num17; then the sign flip through 0x80000000
				// gives -num19 -> travel = half width + 1.5 * bandWidth.
				// HYPOTHESIS: anchoredPosition.x = lerp(-travel, travel, smooth).
				float travel = rect.width * 0.5f + bandWidth * 1.5f;
				float x = Mathf.Lerp(0f - travel, travel, smooth);
				bandRect.anchoredPosition = new Vector2(x, 0f);
				// IL: sin(progress * PI) * shineAlpha (native call 0x1803B1560
				// = Mathf.Sin, see ObjectSpin / OpeningCuts / ArinMood).
				float alpha = Mathf.Sin(progress * Mathf.PI) * shineAlpha;
				alpha = Mathf.Clamp01(alpha);
				_shineBand.color = new Color(1f, 1f, 1f, alpha);
			}
		}

		private void OnDestroy()
		{
			if (_pulse != null)
			{
				UnityEngine.Object.Destroy(_pulse.gameObject);
			}
			if (_shineRoot != null)
			{
				UnityEngine.Object.Destroy(_shineRoot.gameObject);
			}
		}

		private static Image MakeImage(string name, Transform parent)
		{
			GameObject gameObject = new GameObject(name, new Type[2]
			{
				typeof(RectTransform),
				typeof(Image)
			});
			if (parent != null)
			{
				gameObject.layer = parent.gameObject.layer;
				RectTransform rectTransform = (RectTransform)gameObject.transform;
				rectTransform.SetParent(parent, false);
				// HYPOTHESIS: all four RectTransform setters read back a default
				// Vector2 from the lift; full-stretch anchors with zero offsets
				// are the standard overlay setup matching the masked button rect.
				rectTransform.anchorMin = Vector2.zero;
				rectTransform.anchorMax = Vector2.one;
				rectTransform.offsetMin = Vector2.zero;
				rectTransform.offsetMax = Vector2.zero;
			}
			Image component = gameObject.GetComponent<Image>();
			if (component != null)
			{
				component.raycastTarget = false;
			}
			return component;
		}

		private static void CopyShape(Image source, Image target)
		{
			if (source != null && target != null)
			{
				target.sprite = source.sprite;
				target.type = source.type;
				target.preserveAspect = source.preserveAspect;
				target.pixelsPerUnitMultiplier = source.pixelsPerUnitMultiplier;
				target.fillCenter = true;
			}
		}

		private static Sprite BandSprite()
		{
			if (_bandSprite == null)
			{
				Texture2D texture2D = new Texture2D(64, 4, TextureFormat.RGBA32, false);
				if (texture2D == null)
				{
					return null;
				}
				texture2D.wrapMode = TextureWrapMode.Clamp;
				texture2D.name = "StartGlowBand";
				Color32[] array = new Color32[256];
				for (int i = 0; i < 64; i++)
				{
					// IL: t = (i + 0.5) / 64; v = 1 - (2t - 1)^2; clamped 0..1;
					// alpha = ROUND_TO_INT(v * 255) (native call 0x1803B2060 is
					// clamp01, 0x1803EDE40 is the float->byte rounding helper).
					float t = ((float)i + 0.5f) * (1f / 64f);
					float centered = t + t - 1f;
					float v = 1f - centered * centered;
					v = Mathf.Clamp01(v);
					// HYPOTHESIS: Color32 is white with the computed alpha
					// (the IL leaves only the 255/65535 packing constants).
					Color32 color = new Color(1f, 1f, 1f, v);
					for (int j = 0; j < 4; j++)
					{
						array[i + j * 64] = color;
					}
				}
				texture2D.SetPixels32(array);
				texture2D.Apply();
				// HYPOTHESIS: Rect/pivot literals lost; full 64x4 sprite rect
				// with centered pivot at 100 pixels per unit (IL shows 100f).
				_bandSprite = Sprite.Create(texture2D, new Rect(0f, 0f, 64f, 4f), new Vector2(0.5f, 0.5f), 100f);
				return _bandSprite;
			}
			return _bandSprite;
		}
	}
}

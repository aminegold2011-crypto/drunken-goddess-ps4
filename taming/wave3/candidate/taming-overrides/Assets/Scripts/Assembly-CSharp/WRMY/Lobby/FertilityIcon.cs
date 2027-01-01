using System;
using System.Collections;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp IL for WRMY.Lobby.FertilityIcon
	// (ilspycmd -il dump) and the ILSpy C# decompilation. Private field layout,
	// method set, constant values (DotSize 26, ShakeTime 0.45, ShakeDistance 10,
	// texture 64x64 RGBA32, sprite pixelsPerUnit 100) and control flow follow the
	// recovered IL. Where the lift replaced native/static loads with unresolved
	// placeholders (static Color literals, Vector2 constructors, Mathf.Sqrt/Sin
	// sites, and the bool @1804EC260 probe) the reconstruction is marked HYPOTHESIS.
	public class FertilityIcon : MonoBehaviour
	{
		// HYPOTHESIS: static Color literals were lost by the IL lift (unresolved
		// unmanaged static loads). DotColor is the notification badge colour and
		// LockedTint the dimmed icon tint used while fertility is locked.
		private static readonly Color DotColor = new Color(1f, 0.25f, 0.25f, 1f);

		private static readonly Color LockedTint = new Color(0.45f, 0.45f, 0.45f, 1f);

		private const float DotSize = 26f;

		private const float ShakeTime = 0.45f;

		private const float ShakeDistance = 10f;

		public SetActive exitButton;

		public SetActive page;

		private Image _image;

		private Text _label;

		private Color _labelColor;

		private GameObject _dot;

		private RectTransform _rt;

		private Vector2 _home;

		private Coroutine _shake;

		private static Sprite _disc;

		private static PlayerData Player
		{
			get
			{
				if (DataManager.instance == null)
				{
					return null;
				}
				return DataManager.instance.nowPlayer;
			}
		}

		private void Awake()
		{
			_rt = (RectTransform)base.transform;
			_home = _rt.anchoredPosition;
			_image = GetComponent<Image>();
			_label = GetComponentInChildren<Text>(true);
			if (_label != null)
			{
				_labelColor = _label.color;
			}
			Button button = GetComponent<Button>();
			if (button != null)
			{
				button.onClick.AddListener(OnClick);
			}
		}

		private void OnEnable()
		{
			FertilityCycle.Changed += Refresh;
		}

		private void OnDisable()
		{
			FertilityCycle.Changed -= Refresh;
			if (_shake != null)
			{
				StopCoroutine(_shake);
				_shake = null;
			}
			if (_rt != null)
			{
				_rt.anchoredPosition = _home;
			}
		}

		private void Refresh()
		{
			PlayerData player = Player;
			bool unlocked = ((player != null) ? player.fertilityUnlocked : false);
			if (_image != null)
			{
				_image.color = (unlocked ? Color.white : LockedTint);
			}
			if (_label != null)
			{
				_label.color = (unlocked ? _labelColor : LockedTint);
			}
			if (_dot == null)
			{
				_dot = MakeDot();
			}
			PlayerData player2 = Player;
			bool active = ((player2 != null && player2.fertilityUnlocked) ? (!player2.fertilityPageSeen) : false);
			_dot.SetActive(active);
		}

		private void OnClick()
		{
			PlayerData player = Player;
			if (player != null && player.fertilityUnlocked)
			{
				if (exitButton != null)
				{
					exitButton.False();
				}
				if (page != null)
				{
					page.True();
				}
				return;
			}
			if (_shake != null)
			{
				StopCoroutine(_shake);
			}
			_shake = StartCoroutine(Shake());
		}

		// HYPOTHESIS: the recovered IL computes t * 55f, invokes the unresolved
		// native trig site 0x1803B1560 (Mathf.Sin), multiplies by ShakeDistance
		// (10f, recovered constant) and writes _home + offset into _rt.
		private IEnumerator Shake()
		{
			float t = 0f;
			while (t < ShakeTime)
			{
				if (_rt != null)
				{
					float offset = Mathf.Sin(t * 55f) * ShakeDistance;
					_rt.anchoredPosition = _home + new Vector2(offset, 0f);
				}
				yield return null;
				t += Time.unscaledDeltaTime;
			}
			if (_rt != null)
			{
				_rt.anchoredPosition = _home;
				_shake = null;
			}
		}

		private GameObject MakeDot()
		{
			GameObject dot = new GameObject("NewDot", typeof(RectTransform), typeof(Image), typeof(Outline));
			RectTransform rt = (RectTransform)dot.transform;
			rt.SetParent(base.transform, false);
			// HYPOTHESIS: the Vector2 operands below were collapsed into shared
			// placeholder locals by the lift; the dot is anchored to the top-right
			// corner with anchor/pivot (1,1), size DotSize x DotSize and an inset
			// of 8 pixels.
			rt.anchorMin = Vector2.one;
			rt.anchorMax = Vector2.one;
			rt.pivot = Vector2.one;
			rt.sizeDelta = Vector2.one * DotSize;
			rt.anchoredPosition = new Vector2(-8f, -8f);
			Image image = dot.GetComponent<Image>();
			if (image != null)
			{
				image.sprite = Disc();
				image.color = DotColor;
				image.raycastTarget = false;
			}
			Outline outline = dot.GetComponent<Outline>();
			if (outline != null)
			{
				// HYPOTHESIS: effectColor read from the shared Color.white static
				// slot and effectDistance operands lost by the lift; standard
				// one-pixel outline offset is used.
				outline.effectColor = Color.white;
				outline.effectDistance = new Vector2(1f, -1f);
			}
			return dot;
		}

		private static Sprite Disc()
		{
			if (_disc == null)
			{
				Texture2D texture = new Texture2D(64, 64, TextureFormat.RGBA32, false);
				for (int y = 0; y < 64; y++)
				{
					for (int x = 0; x < 64; x++)
					{
						// HYPOTHESIS: the recovered IL keeps (x + 0.5f), the 31f
						// constant and the + 0.5f bias, while the sqrt argument
						// (unresolved native site 0x1804A2640) was flattened to a
						// single value. Reconstructed as the 31.5-radius disc
						// distance falloff (matching the sibling badge generator).
						float dx = (float)x - 31.5f;
						float dy = (float)y - 31.5f;
						float dist = Mathf.Sqrt(dx * dx + dy * dy);
						float alpha = Mathf.Clamp01(31f - dist + 0.5f);
						texture.SetPixel(x, y, new Color(1f, 1f, 1f, alpha));
					}
				}
				texture.Apply();
				// HYPOTHESIS: Rect and pivot operands were unresolved in the lift;
				// full 64x64 rect centred on (0.5, 0.5) with 100 pixels per unit.
				_disc = Sprite.Create(texture, new Rect(0f, 0f, 64f, 64f), new Vector2(0.5f, 0.5f), 100f);
				return _disc;
			}
			return _disc;
		}
	}
}

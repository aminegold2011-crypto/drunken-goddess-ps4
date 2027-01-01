using System;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class XwitterIconBadge : MonoBehaviour
	{
		private const float Size = 26f;

		private static readonly Color DotColor = new Color(0.93f, 0.11f, 0.14f, 1f);

		private GameObject _dot;

		private static Sprite _disc;

		private void OnEnable()
		{
			XwitterFeed.Changed += Refresh;
			if (_dot == null)
			{
				GameObject dot = MakeDot();
				_dot = dot;
			}
			PlayerData p = ((DataManager.instance != null) ? DataManager.instance.nowPlayer : null);
			bool active = XwitterFeed.HasUnread(p);
			_dot.SetActive(active);
		}

		private void OnDisable()
		{
			XwitterFeed.Changed -= Refresh;
		}

		private void Refresh()
		{
			if (_dot == null)
			{
				GameObject dot = MakeDot();
				_dot = dot;
			}
			PlayerData p = ((DataManager.instance != null) ? DataManager.instance.nowPlayer : null);
			bool active = XwitterFeed.HasUnread(p);
			_dot.SetActive(active);
		}

		private GameObject MakeDot()
		{
			Type[] components = new Type[3]
			{
				typeof(RectTransform),
				typeof(Image),
				typeof(Outline)
			};
			GameObject gameObject = new GameObject("NewDot", components);
			RectTransform rectTransform = gameObject.GetComponent<RectTransform>();
			rectTransform.SetParent(base.transform, false);
			rectTransform.anchorMax = new Vector2(1f, 1f);
			rectTransform.anchorMin = new Vector2(1f, 1f);
			rectTransform.pivot = new Vector2(1f, 1f);
			rectTransform.sizeDelta = new Vector2(26f, 26f);
			rectTransform.anchoredPosition = new Vector2(0f, 0f);
			Image component = gameObject.GetComponent<Image>();
			component.sprite = Disc();
			component.color = DotColor;
			component.raycastTarget = false;
			Outline component2 = gameObject.GetComponent<Outline>();
			component2.effectColor = DotColor;
			component2.effectDistance = new Vector2(1f, -1f);
			return gameObject;
		}

		private static Sprite Disc()
		{
			if (_disc == null)
			{
				Texture2D texture2D = new Texture2D(64, 64, TextureFormat.RGBA32, false);
				texture2D.wrapMode = TextureWrapMode.Clamp;
				Color32[] array = new Color32[4096];
				for (int i = 0; i < 64; i++)
				{
					float num = (float)i - 31.5f;
					float num2 = num * num;
					for (int j = 0; j < 64; j++)
					{
						float num3 = (float)j - 31.5f;
						float num4 = num3 * num3 + num2;
						float num5 = ((num4 > 0f) ? Mathf.Sqrt(num4) : 0f);
						float num6 = Mathf.Clamp01(31.5f - num5 + 0.5f);
						byte a = (byte)(num6 * 255f);
						array[i * 64 + j] = new Color32(255, 255, 255, a);
					}
				}
				texture2D.SetPixels32(array);
				texture2D.Apply();
				Vector2 pivot = new Vector2(0.5f, 0.5f);
				Sprite disc = Sprite.Create(texture2D, new Rect(0f, 0f, 64f, 64f), pivot, 100f);
				_disc = disc;
				return _disc;
			}
			return _disc;
		}
	}
}

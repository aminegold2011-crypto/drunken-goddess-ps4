using System;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class SystemLogEntry : MonoBehaviour
	{
		public Text textComponent;

		public CanvasGroup canvasGroup;

		public float displayDuration = 10f;

		public float fadeOutDuration = 1f;

		public float spawnFadeDuration = 0.3f;

		public float age;

		public bool fading;

		public bool destroyed;

		public bool IsExpired => destroyed;

		public void SetText(string text)
		{
			if (textComponent != null)
			{
				textComponent.text = text;
			}
			age = 0f;
			fading = false;
			if (canvasGroup != null)
			{
				canvasGroup.alpha = 0f;
			}
		}

		public unsafe void SetOutlineColor(Color c)
		{
			//IL_00b8: Expected VT, but got Ref
			if (textComponent != null)
			{
				Outline component = textComponent.GetComponent<Outline>();
				Outline outline2;
				if (component == null)
				{
					GameObject gameObject = textComponent.gameObject;
					Outline outline = gameObject.AddComponent<Outline>();
					Vector2 effectDistance = default;
					outline.effectDistance = effectDistance;
					outline2 = outline;
				}
				else
				{
					outline2 = component;
				}
				object obj = default;
				outline2.effectColor = (Color)(&obj);
			}
		}

		private void Update()
		{
			//IL_0180: Expected F4, but got I4
			if (destroyed)
			{
				return;
			}
			float deltaTime = Time.deltaTime;
			float num = deltaTime + age;
			age = num;
			if (!(canvasGroup != null))
			{
				return;
			}
			float num4;
			if (!(spawnFadeDuration > age))
			{
				if (displayDuration > age)
				{
					canvasGroup.alpha = 1f;
					return;
				}
				float num2 = age - displayDuration;
				float num3 = num2 / fadeOutDuration;
				if (!(num3 < 1f))
				{
					destroyed = true;
					canvasGroup.alpha = 0f;
					return;
				}
				num4 = 1f - num3;
			}
			else
			{
				num4 = age / spawnFadeDuration;
				if (!(0f > num4))
				{
					if (num4 > 1f)
					{
						num4 = 1f;
					}
				}
				else
				{
					num4 = 0f;
				}
				if ((object)canvasGroup == null)
				{
					throw new NullReferenceException();
				}
			}
			canvasGroup.alpha = num4;
		}
	}
}

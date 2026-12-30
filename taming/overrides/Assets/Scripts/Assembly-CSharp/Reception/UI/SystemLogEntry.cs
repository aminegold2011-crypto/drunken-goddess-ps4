using System;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	// Reconstructed from recovered Assembly-CSharp.dll IL (RVA 0xdd874..0xddc30).
	// SetOutlineColor: the recovered IL lost the Color argument load (uninitialized
	// object local passed by address to Shadow.set_effectColor plus Cpp2IL's
	// "non empty stack" warning); the parameter c is restored as the effectColor.
	// The Vector2 literal for effectDistance was also lost in IL (default struct);
	// the AddComponent<Outline>() default (1,-1) is left in place rather than
	// writing (0,0), which would make the outline invisible.
	public class SystemLogEntry : MonoBehaviour
	{
		public Text textComponent;

		public CanvasGroup canvasGroup;

		public float displayDuration = 10f;

		public float fadeOutDuration = 1f;

		public float spawnFadeDuration = 0.3f;

		private float age;

		private bool fading;

		private bool destroyed;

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

		public void SetOutlineColor(Color c)
		{
			if (textComponent == null)
			{
				return;
			}
			Outline outline = textComponent.GetComponent<Outline>();
			if (outline == null)
			{
				outline = textComponent.gameObject.AddComponent<Outline>();
			}
			outline.effectColor = c;
		}

		private void Update()
		{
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

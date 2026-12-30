using System;
using DG.Tweening;
using DG.Tweening.Core;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class HeartGauge : MonoBehaviour
	{
		[Tooltip("Frame Image (heart_guage)")]
		public Image frameImage;

		[Tooltip("Gauge Filled Image (Image Type=Filled, Fill Method=Vertical, Fill Origin=Bottom)")]
		public Image fillImage;

		[Tooltip("Number displayed on the guage (ex: 'Lv.12', '52%')")]
		public Text valueText;

		private const float FillTweenDuration = 5f;

		private float targetFill = -1f;

		private float targetValue;

		private float shownFill;

		internal float shownValue;

		private Func<float, string> format;

		private bool numberTweened = true;

		private Tween fillTween;

		public float ShownValue => shownValue;

		public void SetValue(float fill01, float numericValue, Func<float, string> formatter, bool tweenNumber = true)
		{
			format = formatter;
			numberTweened = tweenNumber;
			float clamped = Mathf.Clamp01(fill01);
			if (targetFill < 0f)
			{
				targetFill = clamped;
				targetValue = numericValue;
				shownFill = clamped;
				shownValue = numericValue;
				ApplyShown();
				return;
			}
			if (Mathf.Approximately(targetFill, clamped) && Mathf.Approximately(targetValue, numericValue))
			{
				return;
			}
			targetFill = clamped;
			targetValue = numericValue;
			float startFill = shownFill;
			float startValue = shownValue;
			if (fillTween != null)
			{
				fillTween.Kill();
			}
			if (!numberTweened)
			{
				shownValue = numericValue;
			}
			DOSetter<float> setter = delegate(float t)
			{
				float progress = Mathf.Clamp01(t);
				shownFill = startFill + (clamped - startFill) * progress;
				if (numberTweened)
				{
					shownValue = startValue + (numericValue - startValue) * Mathf.Clamp01(t);
				}
				ApplyShown();
			};
			fillTween = DOTween.To(() => 0f, setter, 1f, FillTweenDuration).SetEase(Ease.OutQuad);
		}

		private void ApplyShown()
		{
			if (fillImage != null)
			{
				fillImage.fillAmount = shownFill;
			}
			if (valueText != null && format != null)
			{
				valueText.text = format(shownValue);
			}
		}

		private void OnDestroy()
		{
			if (fillTween != null)
			{
				fillTween.Kill();
			}
		}
	}
}

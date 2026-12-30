using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class HeartGauge : MonoBehaviour
	{
		[Serializable]
		[CompilerGenerated]
		private sealed class _003C_003Ec
		{
			public static readonly _003C_003Ec _003C_003E9;

			public static DOGetter<float> _003C_003E9__13_0;

			static _003C_003Ec()
			{
				_003C_003Ec obj = new _003C_003Ec();
				_003C_003E9 = obj;
			}

			internal float _003CSetValue_003Eb__13_0()
			{
				//IL_0006: Expected F4, but got I4
				return 0f;
			}
		}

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

		public float shownValue;

		private Func<float, string> format;

		private bool numberTweened = true;

		private Tween fillTween;

		public float ShownValue => shownValue;

		public void SetValue(float fill01, float numericValue, Func<float, string> formatter, bool tweenNumber = true)
		{
			//IL_0022: Unknown result type (might be due to invalid IL or missing references)
			//IL_0027: Expected Obj, but got Unknown
			//IL_009d: Expected F4, but got I4
			object obj = this + 72;
			format = formatter;
			bool flag = default;
			numberTweened = flag;
			float num;
			if (!(0f > fill01))
			{
				bool flag2 = !(fill01 > 1f);
				num = fill01;
				if (!flag2)
				{
					num = 1f;
				}
			}
			else
			{
				num = 0f;
			}
			float clamped = num;
			if (!(0f > targetFill))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433350");
				object obj2 = default;
				if (obj2 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433350");
					object obj3 = default;
					if (obj3 != null)
					{
						return;
					}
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
				DOGetter<float> getter = _003C_003Ec._003C_003E9__13_0;
				if (_003C_003Ec._003C_003E9__13_0 == null)
				{
					getter = (_003C_003Ec._003C_003E9__13_0 = () =>
					{
						//IL_0006: Expected F4, but got I4
						return 0f;
					});
				}
				DOSetter<float> setter = (float num10) =>
				{
					//IL_0069: Expected F4, but got I4
					//IL_0134: Expected F4, but got I4
					HeartGauge heartGauge = this;
					float num3 = default;
					float num2 = ((0f > num3) ? 0f : ((num3 > 1f) ? 1f : num3));
					float num4 = clamped - startFill;
					float num5 = num4 * num2;
					float num6 = num5 + startFill;
					heartGauge.shownFill = num6;
					HeartGauge heartGauge2 = this;
					if (heartGauge2.numberTweened)
					{
						if (!(0f > num3))
						{
							if (num3 > 1f)
							{
								num3 = 1f;
							}
						}
						else
						{
							num3 = 0f;
						}
						float num7 = numericValue - startValue;
						float num8 = num7 * num3;
						float num9 = num8 + startValue;
						heartGauge2.shownValue = num9;
					}
					ApplyShown();
				};
				TweenerCore<float, float, FloatOptions> t = DOTween.To(getter, setter, 1f, 5f);
				TweenerCore<float, float, FloatOptions> tweenerCore = t.SetEase(Ease.OutQuad);
				fillTween = tweenerCore;
			}
			else
			{
				targetFill = num;
				targetValue = numericValue;
				shownFill = clamped;
				shownValue = numericValue;
				ApplyShown();
			}
		}

		private void ApplyShown()
		{
			if (fillImage != null)
			{
				fillImage.fillAmount = shownFill;
			}
			if (valueText != null && format != null)
			{
				Func<float, string> func = format;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v201 @ rcx_v9 (System.Func`2<System.Single, System.String>)+18] (should have been resolved before IL gen)");
				string text = default;
				valueText.text = text;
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

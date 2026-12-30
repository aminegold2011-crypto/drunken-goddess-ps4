using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class ExpFullPulse : MonoBehaviour
	{
		[Tooltip("Image to apply the brightness pulse to (usually Fill)")]
		public Image target;

		[Tooltip("How dark it gets at the pulse's darkest point (0~1, 1 = no change)")]
		[Range(0f, 1f)]
		public float minBrightness = 0.6f;

		public float pulseDuration = 0.6f;

		private Tween pulseTween;

		private bool isPulsing;

		public void StartPulse()
		{
			if (!isPulsing && target != null)
			{
				isPulsing = true;
				if (pulseTween != null)
				{
					pulseTween.Kill();
				}
				target.color = Color.white;
				TweenerCore<Color, Color, ColorOptions> tweenerCore = target.DOColor(new Color(minBrightness, minBrightness, minBrightness, 1f), pulseDuration);
				TweenerCore<Color, Color, ColorOptions> tweenerCore2 = tweenerCore.SetEase(Ease.InOutSine);
				pulseTween = tweenerCore2.SetLoops(-1, LoopType.Yoyo);
			}
		}

		public void StopPulse()
		{
			if (isPulsing)
			{
				isPulsing = false;
				if (pulseTween != null)
				{
					pulseTween.Kill();
				}
				pulseTween = null;
				if (target != null)
				{
					target.color = Color.white;
				}
			}
		}

		private void OnDisable()
		{
			StopPulse();
		}
	}
}

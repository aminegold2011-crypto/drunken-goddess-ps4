using System;
using System.Collections;
using UnityEngine;
using UnityEngine.UI;

public class GaugeBar : MonoBehaviour
{
	[SerializeField]
	private Image fillImage;

	[SerializeField]
	private float fillDuration = 0.3f;

	private Coroutine fillCoroutine;

	private Coroutine punchRoutine;

	private Vector3? restScale;

	private Color? restFillColor;

	public void SetValueImmediate(float value0to100)
	{
		if (fillCoroutine != null)
		{
			StopCoroutine(fillCoroutine);
			fillCoroutine = null;
		}
		if (fillImage == null)
		{
			return;
		}
		float num = value0to100 / 100f;
		num = Mathf.Clamp01(num);
		fillImage.fillAmount = num;
	}

	public void SetValue(float value0to100)
	{
		if (fillImage == null)
		{
			return;
		}
		float num = value0to100 / 100f;
		num = Mathf.Clamp01(num);
		if (fillCoroutine != null)
		{
			StopCoroutine(fillCoroutine);
		}
		if (0f < fillDuration && isActiveAndEnabled)
		{
			fillCoroutine = StartCoroutine(AnimateFill(num, fillDuration));
		}
		else
		{
			fillImage.fillAmount = num;
		}
	}

	public void SetValue(float value0to100, float duration)
	{
		if (fillImage == null)
		{
			return;
		}
		float num = value0to100 / 100f;
		num = Mathf.Clamp01(num);
		if (fillCoroutine != null)
		{
			StopCoroutine(fillCoroutine);
		}
		if (0f < duration && isActiveAndEnabled)
		{
			fillCoroutine = StartCoroutine(AnimateFill(num, duration));
		}
		else
		{
			fillImage.fillAmount = num;
		}
	}

	public void Punch()
	{
		if (isActiveAndEnabled)
		{
			if (punchRoutine != null)
			{
				StopCoroutine(punchRoutine);
			}
			punchRoutine = StartCoroutine(PunchRoutine());
		}
	}

	private IEnumerator PunchRoutine()
	{
		restScale = transform.localScale;
		if (fillImage != null)
		{
			restFillColor = fillImage.color;
		}
		float t = 0f;
		while (t < 0.35f)
		{
			float num = t / 0.35f;
			Vector3 value = restScale.Value;
			float num2 = Mathf.Sin(num * (float)Math.PI) * 0.12f;
			transform.localScale = value * (1f + num2);
			if (fillImage != null)
			{
				Color value2 = restFillColor.Value;
				float num3 = Mathf.Clamp01(num);
				fillImage.color = new Color(1f + (value2.r - 1f) * num3, 1f + (value2.g - 1f) * num3, 1f + (value2.b - 1f) * num3, value2.a);
			}
			yield return null;
			t += Time.deltaTime;
		}
		transform.localScale = restScale.Value;
		if (fillImage != null)
		{
			fillImage.color = restFillColor.Value;
		}
	}

	private IEnumerator AnimateFill(float target, float duration)
	{
		float start = fillImage.fillAmount;
		float timer = 0f;
		while (timer < duration)
		{
			timer += Time.deltaTime;
			float num = Mathf.Clamp01(timer / duration);
			fillImage.fillAmount = (target - start) * num + start;
			yield return null;
		}
		fillImage.fillAmount = target;
	}
}

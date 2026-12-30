using System.Collections;
using UnityEngine;
using UnityEngine.UI;

public class GambleRoulette : MonoBehaviour
{
	[Header("Parts")]
	[SerializeField]
	private CanvasGroup group;

	[SerializeField]
	private Text titleText;

	[SerializeField]
	private Text chanceText;

	[SerializeField]
	private RectTransform successZone;

	[SerializeField]
	private Image successZoneImage;

	[SerializeField]
	private RectTransform needle;

	[SerializeField]
	private Text resultText;

	[Header("Timing")]
	[SerializeField]
	private float fadeDuration = 0.25f;

	[SerializeField]
	private float spinDuration = 2.8f;

	[Tooltip("How many times the needle sweeps across the bar before stopping")]
	[SerializeField]
	private int sweeps = 4;

	[SerializeField]
	private float resultHoldDuration = 1.1f;

	[Header("Colors")]
	[SerializeField]
	private Color successColor;

	[SerializeField]
	private Color failColor;

	private Color zoneBaseColor;

	public bool LastSuccess { get; private set; }

	private void Awake()
	{
		if (successZoneImage != null)
		{
			zoneBaseColor = successZoneImage.color;
		}
	}

	public IEnumerator Roll(float percent)
	{
		gameObject.SetActive(true);
		if (group != null)
		{
			group.alpha = 0f;
		}
		LastSuccess = Random.value < percent / 100f;
		SetText(titleText, LanguageManager.GetText("undress_gamble_title"), LanguageManager.GetCurrentFont());
		SetText(chanceText, string.Format(LanguageManager.GetText("undress_gamble_chance"), Mathf.RoundToInt(percent)), LanguageManager.GetCurrentFont());
		SetText(resultText, "", LanguageManager.GetCurrentFont());
		if (successZoneImage != null)
		{
			successZoneImage.color = zoneBaseColor;
		}
		SetNeedle(0f);
		float target = PickStop(successZone.anchorMin.x, successZone.anchorMax.x, LastSuccess);
		float distance = (float)sweeps + target;
		float t = 0f;
		yield return null;
		yield return Fade(0f, 1f);
		while (t < spinDuration)
		{
			float num = Mathf.Clamp01(t / spinDuration);
			float num2 = 1f - num;
			float num3 = 1f - num2 * num2 * num2;
			SetNeedle(Mathf.Repeat(num3 * distance, 1f));
			yield return null;
			t += Time.deltaTime;
		}
		SetNeedle(target);
		SetText(resultText, LanguageManager.GetText(LastSuccess ? "undress_gamble_success" : "undress_gamble_fail"), LanguageManager.GetCurrentFont());
		if (resultText != null)
		{
			resultText.color = LastSuccess ? successColor : failColor;
		}
		if (successZoneImage != null)
		{
			successZoneImage.color = LastSuccess ? successColor : failColor;
		}
		yield return new WaitForSeconds(resultHoldDuration);
		yield return Fade(1f, 0f);
		gameObject.SetActive(false);
	}

	private static float PickStop(float zoneMin, float zoneMax, bool success)
	{
		if (success)
		{
			float margin = Mathf.Max(0.02f, (zoneMax - zoneMin) * 0.25f);
			return Random.Range(zoneMin + margin, zoneMax - margin);
		}
		float before = Mathf.Max(0f, zoneMin - 0.02f);
		float after = Mathf.Max(0f, 1f - zoneMax - 0.02f);
		float total = before + after;
		if (total <= 0f)
		{
			return 0f;
		}
		float value = Random.Range(0f, total);
		if (value < before)
		{
			return value;
		}
		return value - before + zoneMax + 0.02f;
	}

	private void SetNeedle(float x)
	{
		if (needle != null)
		{
			Vector2 anchors = new Vector2(x, 0.5f);
			needle.anchorMin = anchors;
			needle.anchorMax = anchors;
			needle.anchoredPosition = Vector2.zero;
		}
	}

	private IEnumerator Fade(float from, float to)
	{
		if (group != null)
		{
			float t = 0f;
			while (t < fadeDuration)
			{
				float num = Mathf.Clamp01(t / fadeDuration);
				group.alpha = (to - from) * num + from;
				yield return null;
				t += Time.deltaTime;
			}
			group.alpha = to;
		}
	}

	private static void SetText(Text text, string value, Font font)
	{
		if (text != null)
		{
			text.text = value;
			if (font != null)
			{
				text.font = font;
			}
		}
	}
}

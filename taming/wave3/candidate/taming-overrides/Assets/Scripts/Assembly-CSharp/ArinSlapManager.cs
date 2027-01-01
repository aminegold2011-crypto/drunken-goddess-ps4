using System.Collections;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.UI;

public class ArinSlapManager : MonoBehaviour
{
	[SerializeField]
	private GameObject arinSlap;

	[SerializeField]
	private GameObject cut1;

	[SerializeField]
	private GameObject cut2;

	[SerializeField]
	private Image cut1_bg;

	[SerializeField]
	private Image cut1_text;

	[SerializeField]
	private Image cut1_line;

	[SerializeField]
	private Image cut2_bg;

	[SerializeField]
	private Image cut2_body;

	[SerializeField]
	private Image cut2_face;

	[SerializeField]
	private Image cut2_nipple;

	[SerializeField]
	private Image cut2_top;

	[SerializeField]
	private Image cut2_bottom;

	[SerializeField]
	private Image cut2_line;

	[SerializeField]
	private Sprite[] cut1_textSprites;

	[SerializeField]
	private Sprite[] cut2_nippleSprites;

	[SerializeField]
	private UIManager uiManager;

	[SerializeField]
	private SoundManager soundManager;

	public void SetNippleSprite(int nippleSize)
	{
		cut2_nipple.sprite = cut2_nippleSprites[nippleSize - 1];
	}

	public IEnumerator ArinSlap()
	{
		arinSlap.SetActive(true);
		yield return ShowSlapEffect();
	}

	private IEnumerator ShowSlapEffect()
	{
		CanvasGroup cut1CG = cut1.GetComponent<CanvasGroup>();
		if (cut1CG == null)
		{
			cut1CG = cut1.AddComponent<CanvasGroup>();
		}
		CanvasGroup cut2CG = cut2.GetComponent<CanvasGroup>();
		if (cut2CG == null)
		{
			cut2CG = cut2.AddComponent<CanvasGroup>();
		}

		Vector3 originalPos = cut1_bg != null ? cut1_bg.transform.localPosition : Vector3.zero;
		float shakeTime = 0.35f;
		float shakeAmount = 18f;
		float elapsed = 0f;
		Coroutine cut1BgShake = null;
		Coroutine cut2BgShake = null;

		cut1.SetActive(true);
		cut2.SetActive(false);
		cut1CG.alpha = 0f;
		cut2CG.alpha = 0f;

		if (cut1_text != null && cut1_textSprites != null && cut1_textSprites.Length > 0)
		{
			int languageIndex = 0;
			if (LangManager.Instance != null)
			{
				languageIndex = (int)LangManager.Instance.CurrentLanguage;
			}
			if (languageIndex < 0 || languageIndex >= cut1_textSprites.Length)
			{
				languageIndex = 0;
			}
			cut1_text.sprite = cut1_textSprites[languageIndex];
		}

		if (cut1_bg != null)
		{
			cut1BgShake = StartCoroutine(ShakeBgVertical(cut1_bg));
		}
		yield return FadeCanvasGroupAlpha(cut1CG, 0f, 1f, 0.08f);
		yield return new WaitForSeconds(shakeTime);
		yield return FadeCanvasGroupAlpha(cut1CG, 1f, 0f, 0.12f);
		if (cut1BgShake != null)
		{
			StopCoroutine(cut1BgShake);
			cut1BgShake = null;
		}
		if (cut1_bg != null)
		{
			cut1_bg.transform.localPosition = originalPos;
		}
		cut1.SetActive(false);

		cut2.SetActive(true);
		if (uiManager != null && cut2_nippleSprites != null && cut2_nippleSprites.Length > 0)
		{
			int nippleSize = Mathf.Clamp(uiManager.CurrentPose, 1, cut2_nippleSprites.Length);
			SetNippleSprite(nippleSize);
		}

		originalPos = cut2_bg != null ? cut2_bg.transform.localPosition : Vector3.zero;
		if (cut2_bg != null)
		{
			cut2BgShake = StartCoroutine(ShakeBgDiagonal(cut2_bg));
		}
		yield return FadeCanvasGroupAlpha(cut2CG, 0f, 1f, 0.1f);
		if (cut2BgShake != null)
		{
			StopCoroutine(cut2BgShake);
			cut2BgShake = null;
		}
		if (cut2_bg != null)
		{
			cut2_bg.transform.localPosition = originalPos;
		}

		elapsed = 0f;
		while (elapsed < shakeTime)
		{
			elapsed += Time.deltaTime;
			if (cut2_bg != null)
			{
				float decay = 1f - Mathf.Clamp01(elapsed / shakeTime);
				float offsetX = Mathf.Sin(elapsed * 70f) * shakeAmount * decay;
				cut2_bg.transform.localPosition = originalPos + new Vector3(offsetX, 0f, 0f);
			}
			yield return null;
		}
		if (cut2_bg != null)
		{
			cut2_bg.transform.localPosition = originalPos;
		}
		yield return FadeCanvasGroupAlpha(cut2CG, 1f, 0f, 0.18f);
		cut2.SetActive(false);
		if (arinSlap != null)
		{
			arinSlap.SetActive(false);
		}
	}

	private IEnumerator ShakeBgVertical(Image bgImage)
	{
		Vector3 originalPos = bgImage.transform.localPosition;
		float speed = 20f;
		while (true)
		{
			float num = Time.time * speed;
			float divided = num / 20f;
			float floored = Mathf.Floor(divided);
			float wrapped = num - floored * 20f;
			if (!(0f > wrapped) && !(wrapped > 20f))
			{
				bgImage.transform.localPosition = originalPos + new Vector3(0f, wrapped - 10f, 0f);
			}
			yield return null;
		}
	}

	private IEnumerator ShakeBgDiagonal(Image bgImage)
	{
		Vector3 originalPos = bgImage.transform.localPosition;
		float speed = 20f;
		while (true)
		{
			float num = Time.time * speed;
			float divided = num / 10f;
			float floored = Mathf.Floor(divided);
			float wrapped = num - floored * 10f;
			if (!(0f > wrapped) && !(wrapped > 10f))
			{
				bgImage.transform.localPosition = originalPos + new Vector3(wrapped - 5f, wrapped - 5f, 0f);
			}
			yield return null;
		}
	}

	private IEnumerator FadeCanvasGroupAlpha(CanvasGroup cg, float startAlpha, float targetAlpha, float duration)
	{
		float currentTime = 0f;
		while (currentTime < duration)
		{
			currentTime += Time.deltaTime;
			float t = Mathf.Clamp01(currentTime / duration);
			cg.alpha = startAlpha + (targetAlpha - startAlpha) * t;
			yield return null;
		}
		cg.alpha = targetAlpha;
	}
}

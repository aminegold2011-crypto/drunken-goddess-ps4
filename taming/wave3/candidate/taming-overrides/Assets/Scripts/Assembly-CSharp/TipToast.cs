using System;
using System.Collections;
using UnityEngine;
using UnityEngine.UI;

public class TipToast : MonoBehaviour
{
	[SerializeField]
	private CanvasGroup group;

	[SerializeField]
	private Text messageText;

	[SerializeField]
	private float fadeInDuration = 0.3f;

	[SerializeField]
	private float showDuration = 3f;

	[SerializeField]
	private float fadeOutDuration = 0.5f;

	private static TipToast instance;

	private Coroutine routine;

	public static TipToast Instance
	{
		get
		{
			if (instance == null)
			{
				instance = UnityEngine.Object.FindFirstObjectByType<TipToast>(FindObjectsInactive.Include);
			}
			return instance;
		}
	}

	// HYPOTHESIS (IL-loss ledger): IsShowing's IL compared the Coroutine handle with
	// both `< 0` and `== null` (Cpp2IL null-check pair for UnityEngine.Object); the
	// recovered intent is a non-null routine check.
	public static bool IsShowing
	{
		get
		{
			if (instance == null)
			{
				return false;
			}
			return instance.routine != null;
		}
	}

	public void Show(string key)
	{
		string text = LanguageManager.GetText(key);
		ShowText(text);
	}

	public void ShowText(string message)
	{
		instance = this;
		base.gameObject.SetActive(true);
		// HYPOTHESIS: IL guards messageText with a null check; font assignment only when a
		// current font exists.
		if (messageText != null)
		{
			messageText.text = message;
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				messageText.font = currentFont;
			}
		}
		if (routine != null)
		{
			StopCoroutine(routine);
		}
		routine = StartCoroutine(ShowRoutine());
	}

	public void ShowTextWhen(string message, Func<bool> ready)
	{
		instance = this;
		base.gameObject.SetActive(true);
		if (routine != null)
		{
			StopCoroutine(routine);
		}
		routine = StartCoroutine(WaitThenShow(message, ready));
	}

	// HYPOTHESIS (IL-loss ledger): Cpp2IL collapsed the two nested IEnumerator state
	// machines into classes with reused `if (!flag)` dispatch, literal "Method not found
	// @18032C750" NotSupportedException calls and "Unmanaged memory load" field reads
	// (TipToast fields +0x20 group, +0x30 fadeInDuration, +0x34 showDuration,
	// +0x38 fadeOutDuration). The clean iterators below restore the state machines:
	//  - WaitThenShow: fade group to alpha 0 (if group exists), yield one frame,
	//    poll ready() each frame until it returns true, then ShowText(message).
	//  - ShowRoutine: capture start alpha, fade in over fadeInDuration (clamped t/dur,
	//    start + (1-start)*k), hold showDuration, fade out over fadeOutDuration
	//    (1 - t/dur), set alpha 0 and deactivate the GameObject.
	private IEnumerator WaitThenShow(string message, Func<bool> ready)
	{
		if (group != null)
		{
			group.alpha = 0f;
		}
		yield return null;
		while (ready != null && !ready())
		{
			yield return null;
		}
		if (ready != null)
		{
			ShowText(message);
		}
	}

	private IEnumerator ShowRoutine()
	{
		float start = ((group != null) ? group.alpha : 0f);
		float t = 0f;
		while (t < fadeInDuration)
		{
			if (group != null)
			{
				float k = Mathf.Clamp01(t / fadeInDuration);
				group.alpha = start + (1f - start) * k;
			}
			yield return null;
			t += Time.deltaTime;
		}
		if (group != null)
		{
			group.alpha = 1f;
		}
		yield return new WaitForSeconds(showDuration);
		t = 0f;
		while (t < fadeOutDuration)
		{
			if (group != null)
			{
				group.alpha = 1f - t / fadeOutDuration;
			}
			yield return null;
			t += Time.deltaTime;
		}
		if (group != null)
		{
			group.alpha = 0f;
		}
		base.gameObject.SetActive(false);
	}
}

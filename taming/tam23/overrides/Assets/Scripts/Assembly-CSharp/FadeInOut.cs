using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

// tam23 owner override (agent-56). Reconstructed from the recovered Assembly-CSharp.dll
// (Cpp2IL-lifted IL, ilspycmd -il -t FadeInOut). Clean 0-error / 0-active-marker reconstruction;
// HYPOTHESIS notes mark every site where the lifted IL lost operands or struct math.
public class FadeInOut : MonoBehaviour
{
	private static FadeInOut Instance__BackingField;

	[SerializeField]
	private Image blackImage;

	[SerializeField]
	private int fadeDuration = 1;

	[SerializeField]
	private int delayBetweenFades = 2;

	[SerializeField]
	private string nextSceneName = "";

	[SerializeField]
	private bool fadeInX;

	[SerializeField]
	private bool fadeInAndOut;

	public static string NextScene = "";

	public static LoadingType NextLoadingType = LoadingType.Massage;

	private bool isLoading;

	public static FadeInOut Instance
	{
		get
		{
			return Instance__BackingField;
		}
		private set
		{
			Instance__BackingField = value;
		}
	}

	// IL: if (blackImage != null && blackImage.gameObject.activeInHierarchy) { Color c = blackImage.color;
	// return <local 6>; } return 0f.  HYPOTHESIS: the final Color field load (c.a) was dropped by Cpp2IL
	// (the float local 6 is never stored); recovered as color.a.
	public float BlackAlpha
	{
		get
		{
			if (blackImage != null && blackImage.gameObject.activeInHierarchy)
			{
				return blackImage.color.a;
			}
			return 0f;
		}
	}

	public bool IsLoading => isLoading;

	// IL (Awake): if (Instance != null) { StartCoroutine(FadeIn()); return; } Instance = this;
	private void Awake()
	{
		if (Instance != null)
		{
			StartCoroutine(FadeIn());
			return;
		}
		Instance = this;
	}

	// IL (Start): if (blackImage == null) { Debug.LogError("Black Image is not assigned in the
	// inspector!"); return; } blackImage.gameObject.SetActive(true); Color color = blackImage.color;
	// blackImage.color = <lost struct>; if (!fadeInX) { if (fadeInAndOut) StartCoroutine(FadeInAndOut());
	// else StartCoroutine(FadeIn()); }
	// HYPOTHESIS: the set_color operand is a default Color local (Cpp2IL lost the struct value);
	// recovered as color.a = 1f (opaque black overlay before fading in).
	private void Start()
	{
		if (blackImage == null)
		{
			Debug.LogError((object)"Black Image is not assigned in the inspector!");
			return;
		}
		blackImage.gameObject.SetActive(true);
		Color color = blackImage.color;
		color.a = 1f;
		blackImage.color = color;
		if (!fadeInX)
		{
			if (!fadeInAndOut)
			{
				StartCoroutine(FadeIn());
				return;
			}
			StartCoroutine(FadeInAndOut());
		}
	}

	// IL (FadeInAndOut state machine): state 0 -> StartCoroutine(FadeIn()); resume ->
	// yield return WaitForSeconds(delayBetweenFades); resume -> StartCoroutine(FadeOut());
	// resume -> SceneManager.LoadScene(nextSceneName).
	private IEnumerator FadeInAndOut()
	{
		yield return StartCoroutine(FadeIn());
		yield return new WaitForSeconds((float)delayBetweenFades);
		yield return StartCoroutine(FadeOut());
		SceneManager.LoadScene(nextSceneName);
	}

	// IL (<FadeIn>d__15::MoveNext):
	//   if (blackImage == null) yield break;
	//   if (!blackImage.gameObject.activeInHierarchy) blackImage.gameObject.SetActive(true);
	//   float elapsedTime = 0f;  (IL stored the -1 state sentinel; HYPOTHESIS: 0f start)
	//   set initial color; while (elapsedTime < (float)fadeDuration) { elapsedTime += Time.deltaTime;
	//   blackImage.color = <faded>; yield return null; }
	//   final color; blackImage.gameObject.SetActive(false);
	// HYPOTHESIS: every Color value written by FadeIn was lost by Cpp2IL (get_color into locals
	// 22/23/24, set_color from a default struct local). Recovered as an alpha fade from 1 to 0 over
	// fadeDuration seconds while preserving the image RGB.
	public IEnumerator FadeIn()
	{
		if (blackImage == null)
		{
			yield break;
		}
		if (!blackImage.gameObject.activeInHierarchy)
		{
			blackImage.gameObject.SetActive(true);
		}
		float elapsedTime = 0f;
		Color color = blackImage.color;
		color.a = 1f;
		blackImage.color = color;
		while (elapsedTime < (float)fadeDuration)
		{
			elapsedTime += Time.deltaTime;
			color = blackImage.color;
			color.a = 1f - Mathf.Clamp01(elapsedTime / (float)fadeDuration);
			blackImage.color = color;
			yield return null;
		}
		color = blackImage.color;
		color.a = 0f;
		blackImage.color = color;
		blackImage.gameObject.SetActive(false);
	}

	// IL (<FadeOut>d__16::MoveNext):
	//   if (blackImage == null) yield break;
	//   if (!blackImage.gameObject.activeInHierarchy) blackImage.gameObject.SetActive(true);
	//   float elapsedTime = 0f;  (IL stored the -1 state sentinel; HYPOTHESIS: 0f start)
	//   while (elapsedTime < (float)fadeDuration) { elapsedTime += Time.deltaTime;
	//   blackImage.color = <faded>; yield return null; }
	//   final color (the last unresolved call is the lost set_color at token 18032C990); return.
	// HYPOTHESIS: Color math lost exactly as in FadeIn; recovered as an alpha fade from 0 to 1.
	private IEnumerator FadeOut()
	{
		if (blackImage == null)
		{
			yield break;
		}
		if (!blackImage.gameObject.activeInHierarchy)
		{
			blackImage.gameObject.SetActive(true);
		}
		float elapsedTime = 0f;
		while (elapsedTime < (float)fadeDuration)
		{
			elapsedTime += Time.deltaTime;
			Color color = blackImage.color;
			color.a = Mathf.Clamp01(elapsedTime / (float)fadeDuration);
			blackImage.color = color;
			yield return null;
		}
		Color color2 = blackImage.color;
		color2.a = 1f;
		blackImage.color = color2;
	}

	public void FadeOutAndLoadScene(string sceneName)
	{
		if (!isLoading)
		{
			isLoading = true;
			StopAllCoroutines();
			StartCoroutine(FadeOutAndLoad(sceneName));
		}
	}

	public void FadeOutAndLoadSceneViaLoading(string sceneName, LoadingType loadingType)
	{
		if (!isLoading)
		{
			isLoading = true;
			NextScene = sceneName;
			NextLoadingType = loadingType;
			StopAllCoroutines();
			StartCoroutine(FadeOutAndLoad("Scenes/Loading"));
		}
	}

	// IL: if (!isLoading) { StopAllCoroutines(); StartCoroutine(FadeThroughRoutine(onBlack)); }
	public void FadeThrough(Action onBlack)
	{
		if (!isLoading)
		{
			StopAllCoroutines();
			StartCoroutine(FadeThroughRoutine(onBlack));
		}
	}

	// IL (<FadeThroughRoutine>d__25::MoveNext):
	//   yield return StartCoroutine(FadeOut()); onBlack?.Invoke();
	//   yield return StartCoroutine(FadeIn());  (the direct Action invoke was lost as an indirect
	//   call through v41.invoke_impl (System.IntPtr)).
	private IEnumerator FadeThroughRoutine(Action onBlack)
	{
		yield return StartCoroutine(FadeOut());
		onBlack?.Invoke();
		yield return StartCoroutine(FadeIn());
	}

	// IL (<FadeOutAndLoad>d__26::MoveNext):
	//   yield return StartCoroutine(FadeOut()); SceneManager.LoadScene(sceneName);
	private IEnumerator FadeOutAndLoad(string sceneName)
	{
		yield return StartCoroutine(FadeOut());
		SceneManager.LoadScene(sceneName);
	}
}

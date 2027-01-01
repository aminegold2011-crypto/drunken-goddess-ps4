using UnityEngine;
using UnityEngine.UI;

public class AlphaFade : MonoBehaviour
{
	[Header("Fade Settings")]
	public float fadeSpeed = 1f;

	public float minAlpha;

	public float maxAlpha = 1f;

	private Image targetImage;

	private bool fadingIn = true;

	private void Awake()
	{
		Image component = GetComponent<Image>();
		targetImage = component;
	}

	private void OnEnable()
	{
		if (targetImage != null)
		{
			Color color = targetImage.color;
			color.a = minAlpha;
			targetImage.color = color;
			fadingIn = true;
		}
	}

	private void Update()
	{
		if (!(targetImage != null))
		{
			return;
		}
		Color color = targetImage.color;
		if (!fadingIn)
		{
			color.a -= Time.deltaTime * fadeSpeed;
			if (color.a <= minAlpha)
			{
				fadingIn = true;
			}
		}
		else
		{
			color.a += Time.deltaTime * fadeSpeed;
			if (color.a >= maxAlpha)
			{
				fadingIn = false;
			}
		}
		targetImage.color = color;
	}
}

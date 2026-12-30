using System.Collections;
using UnityEngine;
using UnityEngine.UI;

public class ArinBlinkController : MonoBehaviour
{
	[Header("Arin Eye Images")]
	[SerializeField]
	private GameObject arinBase;

	[SerializeField]
	private GameObject arinEyeOn;

	[SerializeField]
	private GameObject arinEyeOff;

	[Header("Arin Clothes")]
	[SerializeField]
	private Image arinClothes;

	[Header("Seasonal Clothes Sprites")]
	[SerializeField]
	private Sprite springClothes;

	[SerializeField]
	private Sprite summerClothes;

	[SerializeField]
	private Sprite autumnClothes;

	[SerializeField]
	private Sprite winterClothes;

	[Header("Blink Settings")]
	[SerializeField]
	private float blinkInterval = 4f;

	[SerializeField]
	private float blinkDuration = 0.1f;

	private Coroutine blinkCoroutine;

	private void OnEnable()
	{
		SetSeasonalClothes();
		StartBlinking();
	}

	private void SetSeasonalClothes()
	{
		if (arinClothes == null)
		{
			return;
		}
		int month = DataManager.instance.nowPlayer.currentMonth;
		Sprite sprite;
		if (month == 12 || month == 1 || month == 2)
		{
			sprite = winterClothes;
		}
		else if (month <= 5)
		{
			sprite = springClothes;
		}
		else if (month <= 8)
		{
			sprite = summerClothes;
		}
		else if (month <= 11)
		{
			sprite = autumnClothes;
		}
		else
		{
			sprite = springClothes;
		}
		if (sprite != null)
		{
			arinClothes.sprite = sprite;
		}
	}

	private void OnDisable()
	{
		if (blinkCoroutine != null)
		{
			StopCoroutine(blinkCoroutine);
			blinkCoroutine = null;
		}
	}

	public void StartBlinking()
	{
		if (blinkCoroutine != null)
		{
			StopCoroutine(blinkCoroutine);
			blinkCoroutine = null;
		}
		SetEyeState(eyeOpen: true);
		blinkCoroutine = StartCoroutine(BlinkLoop());
	}

	public void StopBlinking()
	{
		if (blinkCoroutine != null)
		{
			StopCoroutine(blinkCoroutine);
			blinkCoroutine = null;
		}
	}

	private IEnumerator BlinkLoop()
	{
		while (true)
		{
			yield return new WaitForSeconds(blinkInterval);
			SetEyeState(eyeOpen: false);
			yield return new WaitForSeconds(blinkDuration);
			SetEyeState(eyeOpen: true);
		}
	}

	private void SetEyeState(bool eyeOpen)
	{
		if (arinEyeOn != null)
		{
			arinEyeOn.SetActive(eyeOpen);
		}
		if (arinEyeOff != null)
		{
			arinEyeOff.SetActive(!eyeOpen);
		}
	}
}

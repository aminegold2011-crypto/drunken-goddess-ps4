using System.Collections;
using UnityEngine;

public class ArinBlinkControllerSC : MonoBehaviour
{
	[Header("Arin Eye Images")]
	[SerializeField]
	private GameObject arinEyeOn;

	[SerializeField]
	private GameObject arinEyeOff;

	[Header("Blink Settings")]
	[SerializeField]
	private float blinkInterval = 4f;

	[SerializeField]
	private float blinkDuration = 0.1f;

	private Coroutine blinkCoroutine;

	private void OnEnable()
	{
		StartBlinking();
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

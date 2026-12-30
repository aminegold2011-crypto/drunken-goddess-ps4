using System.Collections;
using DG.Tweening;
using UnityEngine;

public class PCPowerToggle : MonoBehaviour
{
	[SerializeField]
	private float lineDuration = 0.12f;

	[SerializeField]
	private float expandDuration = 0.15f;

	private const float MinScale = 0.05f;

	public void PowerOn()
	{
		base.transform.DOKill();
		StopAllCoroutines();
		base.gameObject.SetActive(true);
		base.transform.localScale = new Vector3(MinScale, MinScale, 1f);
		StartCoroutine(PlayPowerOnNextFrame());
	}

	private IEnumerator PlayPowerOnNextFrame()
	{
		yield return null;
		Sequence sequence = DOTween.Sequence();
		sequence.Append(base.transform.DOScaleX(1f, lineDuration).SetEase(Ease.OutQuad));
		sequence.Append(base.transform.DOScaleY(1f, expandDuration).SetEase(Ease.OutBack));
		sequence.SetTarget(base.transform);
	}

	public void PowerOff()
	{
		if (base.gameObject.activeInHierarchy)
		{
			base.transform.DOKill();
			StopAllCoroutines();
			Sequence sequence = DOTween.Sequence();
			sequence.Append(base.transform.DOScaleY(MinScale, expandDuration).SetEase(Ease.InCubic));
			sequence.Append(base.transform.DOScaleX(MinScale, lineDuration).SetEase(Ease.InQuad));
			sequence.OnComplete(delegate
			{
				base.transform.localScale = new Vector3(MinScale, MinScale, 1f);
				base.gameObject.SetActive(false);
			});
			sequence.SetTarget(base.transform);
		}
		else
		{
			base.transform.DOKill();
			base.transform.localScale = new Vector3(MinScale, MinScale, 1f);
			base.gameObject.SetActive(false);
		}
	}
}

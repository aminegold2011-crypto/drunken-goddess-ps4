using System.Collections;
using UnityEngine;

public class UISlideController : MonoBehaviour
{
	[Header("UI Objects To Move")]
	public RectTransform uiObject1;

	public RectTransform uiObject2;

	[Header("Move Settings")]
	public float moveDistance = 200f;

	public float moveDuration = 1f;

	private bool isMoving;

	public void MoveLeft()
	{
		if (!isMoving)
		{
			StartCoroutine(MoveUIObjects(Vector3.left * moveDistance));
		}
	}

	public void MoveRight()
	{
		if (!isMoving)
		{
			StartCoroutine(MoveUIObjects(Vector3.right * moveDistance));
		}
	}

	private IEnumerator MoveUIObjects(Vector3 direction)
	{
		isMoving = true;
		Vector3 startPos1 = uiObject1.anchoredPosition;
		Vector3 startPos2 = uiObject2.anchoredPosition;
		Vector3 targetPos1 = startPos1 + direction;
		Vector3 targetPos2 = startPos2 + direction;
		float elapsed = 0f;
		while (elapsed < moveDuration)
		{
			elapsed += Time.deltaTime;
			float t = elapsed / moveDuration;
			uiObject1.anchoredPosition = Vector3.Lerp(startPos1, targetPos1, t);
			uiObject2.anchoredPosition = Vector3.Lerp(startPos2, targetPos2, t);
			yield return null;
		}
		uiObject1.anchoredPosition = targetPos1;
		uiObject2.anchoredPosition = targetPos2;
		isMoving = false;
	}
}

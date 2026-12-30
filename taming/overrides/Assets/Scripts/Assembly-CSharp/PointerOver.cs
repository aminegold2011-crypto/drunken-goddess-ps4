using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class PointerOver : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Scale Settings")]
	public float hoverScale = 1.2f;

	private Vector3 originalScale;

	private bool isHovered;

	private void Awake()
	{
		originalScale = base.transform.localScale;
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		Button component = GetComponent<Button>();
		if (!(component != null) || component.interactable)
		{
			if (!isHovered)
			{
				originalScale = base.transform.localScale;
				isHovered = true;
			}
			base.transform.localScale = originalScale * hoverScale;
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (isHovered)
		{
			isHovered = false;
			base.transform.localScale = originalScale;
		}
	}

	private void OnDisable()
	{
		isHovered = false;
		base.transform.localScale = originalScale;
	}

	public void CancelHover()
	{
		isHovered = false;
	}
}

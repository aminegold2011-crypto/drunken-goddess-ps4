using UnityEngine;
using UnityEngine.EventSystems;

public class HoverTooltip : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[SerializeField]
	private GameObject tooltip;

	public void SetTooltip(GameObject target)
	{
		tooltip = target;
		if (tooltip != null)
		{
			tooltip.SetActive(value: false);
		}
	}

	private void Awake()
	{
		if (tooltip != null)
		{
			tooltip.SetActive(value: false);
		}
	}

	private void OnDisable()
	{
		if (tooltip != null)
		{
			tooltip.SetActive(value: false);
		}
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		if (tooltip != null)
		{
			tooltip.SetActive(value: true);
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (tooltip != null)
		{
			tooltip.SetActive(value: false);
		}
	}
}

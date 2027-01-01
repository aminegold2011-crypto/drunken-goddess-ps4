using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class PropHover : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
	{
		public GameObject outline;

		public void OnPointerEnter(PointerEventData eventData)
		{
			if (outline != null)
			{
				Image component = outline.GetComponent<Image>();
				if (component.sprite != null)
				{
					outline.SetActive(value: true);
				}
			}
		}

		public void OnPointerExit(PointerEventData eventData)
		{
			if (outline != null)
			{
				outline.SetActive(value: false);
			}
		}

		private void OnDisable()
		{
			if (outline != null)
			{
				outline.SetActive(value: false);
			}
		}
	}
}

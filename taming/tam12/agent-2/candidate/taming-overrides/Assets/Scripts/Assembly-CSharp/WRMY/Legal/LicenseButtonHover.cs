using UnityEngine;
using UnityEngine.EventSystems;

namespace WRMY.Legal
{
	public class LicenseButtonHover : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
	{
		public GameObject normal;

		public GameObject highlight;

		private void OnEnable()
		{
			Set(on: false);
		}

		private void OnDisable()
		{
			Set(on: false);
		}

		public void OnPointerEnter(PointerEventData e)
		{
			Set(on: true);
		}

		public void OnPointerExit(PointerEventData e)
		{
			Set(on: false);
		}

		private void Set(bool on)
		{
			if (normal != null)
			{
				bool active = (byte)((on ? 1u : 0u) ^ 1u) != 0;
				normal.SetActive(active);
			}
			if (highlight != null)
			{
				highlight.SetActive(on);
			}
		}
	}
}

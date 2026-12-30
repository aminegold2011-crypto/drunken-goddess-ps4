using UnityEngine;
using UnityEngine.EventSystems;

namespace WRMY.Lobby
{
	public class BlockedSpotLink : MonoBehaviour, IPointerClickHandler, IEventSystemHandler
	{
		public BlockedSpot target;

		public void OnPointerClick(PointerEventData eventData)
		{
			if (target != null && target.isActiveAndEnabled)
			{
				target.OnPointerClick(eventData);
			}
		}
	}
}

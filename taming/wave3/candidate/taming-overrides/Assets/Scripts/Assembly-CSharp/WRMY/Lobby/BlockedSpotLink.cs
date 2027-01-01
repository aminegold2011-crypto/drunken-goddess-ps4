using UnityEngine;
using UnityEngine.EventSystems;

namespace WRMY.Lobby
{
	public class BlockedSpotLink : MonoBehaviour, IPointerClickHandler, IEventSystemHandler
	{
		public BlockedSpot target;

		public void OnPointerClick(PointerEventData eventData)
		{
			if (target == null || !target.isActiveAndEnabled)
			{
				return;
			}
			if (eventData.button != PointerEventData.InputButton.Left)
			{
				return;
			}
			// Recovered IL started BlockedSpot's <ClickRoutine>d__10 iterator directly;
			// route through the target's public click handler so the same guards/coroutine run.
			target.OnPointerClick(eventData);
		}
	}
}

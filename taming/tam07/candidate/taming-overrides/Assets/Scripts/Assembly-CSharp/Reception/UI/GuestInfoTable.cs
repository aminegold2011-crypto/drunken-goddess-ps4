using Reception.Controllers;
using Reception.Data;
using UnityEngine;

namespace Reception.UI
{
	public class GuestInfoTable : MonoBehaviour
	{
		[Tooltip("Row component for Slot 1~4 (4つ)")]
		public GuestInfoRow[] rows = new GuestInfoRow[4];

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			int obj = 0;
			do
			{
				GuestInfoRow[] array = rows;
				if (obj < array.Length)
				{
					if (array[obj] != null)
					{
						GuestInfoRow[] array2 = rows;
						GuestGameState[] guests = gameState.guests;
						int slotIndex = obj + 1;
						array2[obj].UpdateRow(slotIndex, guests[obj]);
					}
					obj++;
					continue;
				}
				break;
			}
			while (obj < 4);
		}
	}
}

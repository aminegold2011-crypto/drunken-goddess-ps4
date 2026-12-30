using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;

namespace WRMY.Lobby
{
	public class BlockedSpot : MonoBehaviour, IPointerClickHandler, IEventSystemHandler
	{
		[Tooltip("Unique name of this place, used to remember the first click of the day")]
		public string id;

		public PlayerManager playerManager;

		public DialogueManager dialogueManager;

		[Tooltip("PlayerManager key of the spot in front of this place")]
		public string spotKey;

		[Tooltip("Resources/Dialogue/... shown on the first click of the day")]
		public string firstDialogue;

		[Tooltip("Resources/Dialogue/... shown on later clicks the same day")]
		public string againDialogue;

		private static readonly HashSet<string> seenToday = new HashSet<string>();

		private static int seenDate = -1;

		private bool busy;

		public void OnPointerClick(PointerEventData eventData)
		{
			if (eventData.button != PointerEventData.InputButton.Left || busy)
			{
				return;
			}
			if (dialogueManager != null && dialogueManager.IsOpen)
			{
				return;
			}
			busy = true;
			StartCoroutine(ClickRoutine());
		}

		private IEnumerator ClickRoutine()
		{
			if (playerManager != null)
			{
				if (!string.IsNullOrEmpty(spotKey))
				{
					playerManager.ShowPlayer(spotKey);
				}
				yield return playerManager.WaitUntilArrived();
			}
			if (dialogueManager != null)
			{
				bool firstToday = MarkSeen(id);
				string fileName = (firstToday ? firstDialogue : againDialogue);
				dialogueManager.ShowDialogue(fileName);
			}
			busy = false;
		}

		private static bool MarkSeen(string key)
		{
			int today = Today();
			if (today != seenDate)
			{
				seenToday.Clear();
				seenDate = today;
			}
			return seenToday.Add(key ?? "");
		}

		private static int Today()
		{
			if (DataManager.instance != null && DataManager.instance.nowPlayer != null)
			{
				PlayerData nowPlayer = DataManager.instance.nowPlayer;
				return (nowPlayer.currentYear * 100 + nowPlayer.currentMonth) * 100 + nowPlayer.currentDay;
			}
			return 0;
		}

		public BlockedSpot()
		{
			againDialogue = "Map/not_yet";
		}
	}
}

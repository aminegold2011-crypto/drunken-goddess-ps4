using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public class LockerOutOfOrderSign : MonoBehaviour
	{
		public Image door;

		public Sprite doorOpenSprite;

		public GameObject paperClosed;

		public GameObject paperOpen;

		private void OnEnable()
		{
			Refresh();
		}

		private void LateUpdate()
		{
			Refresh();
		}

		private void Refresh()
		{
			bool isOut = false;
			if (DataManager.instance != null)
			{
				PlayerData nowPlayer = DataManager.instance.nowPlayer;
				if (nowPlayer != null && nowPlayer.lockerFoundDay >= 0)
				{
					isOut = nowPlayer.lockerFoundDay >= nowPlayer.daysSinceArinArrived;
				}
			}
			bool open = door != null && doorOpenSprite != null && door.sprite == doorOpenSprite;
			Set(paperClosed, !open && isOut);
			Set(paperOpen, open && isOut);
		}

		private static void Set(GameObject go, bool on)
		{
			if (go != null && go.activeSelf != on)
			{
				go.SetActive(on);
			}
		}
	}
}

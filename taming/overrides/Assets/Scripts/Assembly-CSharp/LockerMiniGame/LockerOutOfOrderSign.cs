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
			bool flag = DataManager.instance != null;
			bool flag2 = !flag;
			bool flag3 = false;
			if (!flag2)
			{
				DataManager instance = DataManager.instance;
				bool flag4 = instance.nowPlayer == null;
				flag3 = false;
				if (!flag4)
				{
					DataManager instance2 = DataManager.instance;
					PlayerData nowPlayer = instance2.nowPlayer;
					if (nowPlayer.lockerFoundDay < 0)
					{
						flag3 = false;
					}
					else
					{
						int obj = nowPlayer.lockerFoundDay - nowPlayer.daysSinceArinArrived;
						int num = nowPlayer.lockerFoundDay ^ nowPlayer.daysSinceArinArrived;
						int num2 = nowPlayer.lockerFoundDay ^ obj;
						int num3 = num & num2;
						bool flag5 = num3 < 0;
						bool flag6 = obj < 0;
						flag3 = flag6 != flag5;
					}
				}
			}
			bool flag8;
			if (door != null && doorOpenSprite != null)
			{
				Image image = door;
				bool flag7 = image.sprite == doorOpenSprite;
				flag8 = flag7;
			}
			else
			{
				flag8 = false;
			}
			int obj2 = (flag8 ? 1 : 0) ^ 1;
			bool flag9 = (obj2 & (flag3 ? 1 : 0)) != 0;
			if (paperClosed != null)
			{
				bool activeSelf = paperClosed.activeSelf;
				if (activeSelf != flag9)
				{
					paperClosed.SetActive(flag9);
				}
			}
			bool flag10 = flag8 & flag3;
			if (paperOpen != null)
			{
				bool activeSelf2 = paperOpen.activeSelf;
				if (activeSelf2 != flag10)
				{
					paperOpen.SetActive(flag10);
				}
			}
		}

		private static void Set(GameObject go, bool on)
		{
			if (go != null)
			{
				bool activeSelf = go.activeSelf;
				if (activeSelf != on)
				{
					go.SetActive(on);
				}
			}
		}
	}
}

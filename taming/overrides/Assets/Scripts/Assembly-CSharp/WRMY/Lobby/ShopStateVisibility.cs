using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	[RequireComponent(typeof(Graphic))]
	public class ShopStateVisibility : MonoBehaviour
	{
		public int shopState = 1;

		private Graphic _graphic;

		private void Awake()
		{
			_graphic = GetComponent<Graphic>();
		}

		private void LateUpdate()
		{
			bool flag = false;
			if (DataManager.instance != null)
			{
				PlayerData nowPlayer = DataManager.instance.nowPlayer;
				if (DataManager.instance.nowPlayer != null)
				{
					flag = nowPlayer.shopState == shopState;
				}
			}
			if (_graphic != null && _graphic.enabled != flag)
			{
				_graphic.enabled = flag;
			}
		}
	}
}

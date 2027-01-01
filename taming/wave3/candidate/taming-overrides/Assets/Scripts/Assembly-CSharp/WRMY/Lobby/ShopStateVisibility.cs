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
			Graphic component = GetComponent<Graphic>();
			_graphic = component;
		}

		private void LateUpdate()
		{
			bool flag2 = false;
			if (DataManager.instance != null && DataManager.instance.nowPlayer != null)
			{
				flag2 = DataManager.instance.nowPlayer.shopState == shopState;
			}
			if (_graphic != null && _graphic.enabled != flag2)
			{
				_graphic.enabled = flag2;
			}
		}
	}
}

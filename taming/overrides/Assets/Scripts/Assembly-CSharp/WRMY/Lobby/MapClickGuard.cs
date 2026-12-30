using System;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class MapClickGuard : MonoBehaviour
	{
		private static MapClickGuard s_instance;

		private MapHitArea _catcher;

		private float _until;

		public static bool IsHeld
		{
			get
			{
				if (s_instance == null)
				{
					return false;
				}
				return s_instance._until > Time.unscaledTime;
			}
		}

		public static void Hold(float seconds)
		{
			MapClickGuard mapClickGuard = Get();
			if (mapClickGuard != null)
			{
				float until = mapClickGuard._until;
				float num = Time.unscaledTime + seconds;
				if (mapClickGuard._until < num)
				{
					until = num;
				}
				mapClickGuard._until = until;
				mapClickGuard._catcher.raycastTarget = true;
			}
		}

		private void Update()
		{
			if (_catcher.raycastTarget && !(Time.unscaledTime < _until))
			{
				_catcher.raycastTarget = false;
			}
		}

		private static MapClickGuard Get()
		{
			if (s_instance == null)
			{
				MapManager mapManager = UnityEngine.Object.FindAnyObjectByType<MapManager>();
				if (mapManager == null || mapManager.mapRectTransform == null)
				{
					return null;
				}
				Transform parent = mapManager.mapRectTransform.parent;
				if (parent == null)
				{
					return null;
				}
				GameObject gameObject = new GameObject("MapClickGuard", typeof(RectTransform), typeof(CanvasRenderer), typeof(MapHitArea));
				RectTransform rectTransform = (RectTransform)gameObject.transform;
				rectTransform.SetParent(parent, false);
				rectTransform.SetSiblingIndex(mapManager.mapRectTransform.GetSiblingIndex() + 1);
				rectTransform.anchorMin = Vector2.zero;
				rectTransform.anchorMax = Vector2.one;
				rectTransform.offsetMax = Vector2.zero;
				rectTransform.offsetMin = Vector2.zero;
				s_instance = gameObject.AddComponent<MapClickGuard>();
				s_instance._catcher = gameObject.GetComponent<MapHitArea>();
				s_instance._catcher.color = Color.clear;
				s_instance._catcher.raycastTarget = false;
				return s_instance;
			}
			return s_instance;
		}

		private void OnDestroy()
		{
			if (s_instance == this)
			{
				s_instance = null;
			}
		}
	}
}

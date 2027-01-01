using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Rendering;

namespace WRMY.Lobby
{
	// tam23 helper agent-54: reconstructed from Assembly-CSharp.dll IL
	// (WRMY.Lobby.MapClickGuard: get_IsHeld RVA 0x161030, Hold RVA 0x160f68,
	//  Update RVA 0x161108, Get RVA 0x1611a8, OnDestroy RVA 0x1617bc).
	// HYPOTHESIS markers below identify the few operations whose IL call target was
	// not recovered by Cpp2IL (unresolved method call / indirect jump).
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
				// HYPOTHESIS: IL 0x161030 compares _until against Time.unscaledTime via
				// clt + (diff == 0) compound test; equivalent to strict greater-than.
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
				if (!(mapClickGuard._until < num))
				{
					num = until;
				}
				mapClickGuard._until = num;
				mapClickGuard._catcher.raycastTarget = true;
			}
		}

		private void Update()
		{
			if (_catcher.raycastTarget)
			{
				if (!(Time.unscaledTime < _until))
				{
					// HYPOTHESIS: IL_004f-IL_0090 contains an unresolved Cpp2IL indirect
					// call (unresolved at IL_0066/IL_0076); the only state
					// transition consistent with Hold() setting raycastTarget=true is
					// clearing raycastTarget once the hold time expires.
					_catcher.raycastTarget = false;
				}
			}
		}

		private static MapClickGuard Get()
		{
			if (s_instance == null)
			{
				MapManager mapManager = UnityEngine.Object.FindAnyObjectByType<MapManager>();
				if (mapManager != null && mapManager.mapRectTransform != null)
				{
					Transform parent = mapManager.mapRectTransform.parent;
					if (parent != null)
					{
						GameObject gameObject = new GameObject("MapClickGuard", typeof(RectTransform), typeof(CanvasRenderer), typeof(MapHitArea));
						Transform transform = gameObject.transform;
						if (transform.GetType() != typeof(RectTransform))
						{
							throw new IndexOutOfRangeException();
						}
						transform.SetParent(parent, worldPositionStays: false);
						transform.SetSiblingIndex(mapManager.mapRectTransform.GetSiblingIndex() + 1);
						// HYPOTHESIS: IL_0385/IL_03c1 load a null placeholder for the
						// static MousePositionDebug.instance getter (missing method note
						// @1803EDEC0) and pass the uninitialized screen-height local;
						// Screen.height is the only matching call shape.
						Vector2 clickPosition = MousePositionDebug.instance.GetMouseClickPosition(Screen.height);
						RectTransform rectTransform = (RectTransform)transform;
						rectTransform.anchorMin = clickPosition;
						// HYPOTHESIS: anchorMax local 61 was uninitialized because the
						// same GetMouseClickPosition call was elided by Cpp2IL.
						rectTransform.anchorMax = clickPosition;
						Vector2 clickPosition2 = MousePositionDebug.instance.GetMouseClickPosition(Screen.height);
						rectTransform.offsetMax = clickPosition2;
						rectTransform.offsetMin = clickPosition2;
						s_instance = gameObject.AddComponent<MapClickGuard>();
						MapHitArea component = gameObject.GetComponent<MapHitArea>();
						s_instance._catcher = component;

						// HYPOTHESIS: IL_0470-048a passes an uninitialized local to Graphic.color;
						// Color.clear preserves the transparent click-catcher semantics.
						s_instance._catcher.color = Color.clear;
						s_instance._catcher.raycastTarget = false;
						return s_instance;
					}
				}
				// HYPOTHESIS: IL_0514 null path (creation failed) returns null; raw IL
				// returns s_instance when Get() is called with an existing instance.
				return null;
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

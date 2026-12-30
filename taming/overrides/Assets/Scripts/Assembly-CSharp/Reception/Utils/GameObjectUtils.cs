using System;
using System.Collections.Generic;
using UnityEngine;

namespace Reception.Utils
{
	public static class GameObjectUtils
	{
		public static GameObject FindDirectChild(Transform parent, string name)
		{
			if (parent != null)
			{
				for (int num = 0; num < parent.childCount; num++)
				{
					Transform child = parent.GetChild(num);
					if (child.name == name)
					{
						return child.gameObject;
					}
				}
			}
			return null;
		}

		public static GameObject FindDirectChildStartsWith(Transform parent, string prefix)
		{
			// Reconstructed from IL: matches a direct child whose name is exactly
			// `prefix` or `prefix` + "_" + one or more ASCII digits (e.g. "Arm" or
			// "Arm_12"). Cpp2IL emitted `(GameObject)new NullReferenceException()`
			// for the not-found path.
			if (parent != null)
			{
				for (int num = 0; num < parent.childCount; num++)
				{
					Transform child = parent.GetChild(num);
					string name = child.name;
					if (name == prefix)
					{
						return child.gameObject;
					}
					if (name != null && prefix != null && name.Length > prefix.Length + 1 && name.StartsWith(prefix) && name[prefix.Length] == '_')
					{
						bool allDigits = true;
						for (int i = prefix.Length + 1; i < name.Length; i++)
						{
							char c = name[i];
							if (c < '0' || c > '9')
							{
								allDigits = false;
								break;
							}
						}
						if (allDigits)
						{
							return child.gameObject;
						}
					}
				}
			}
			return null;
		}

		public static void ActivateOnlyChild(Transform parent, string targetName)
		{
			if (!(parent != null))
			{
				return;
			}
			for (int num = 0; num < parent.childCount; num++)
			{
				Transform child = parent.GetChild(num);
				GameObject gameObject = child.gameObject;
				string name = child.name;
				gameObject.SetActive(name == targetName);
			}
		}

		public static void DeactivateAllChildren(Transform parent)
		{
			if (!(parent != null))
			{
				return;
			}
			for (int num = 0; num < parent.childCount; num++)
			{
				Transform child = parent.GetChild(num);
				child.gameObject.SetActive(value: false);
			}
		}

		public static void SetChildActive(Transform parent, string childName, bool active)
		{
			if (!(parent != null))
			{
				return;
			}
			GameObject gameObject = null;
			for (int num = 0; num < parent.childCount; num++)
			{
				Transform child = parent.GetChild(num);
				if (child.name == childName)
				{
					gameObject = child.gameObject;
					break;
				}
			}
			if (gameObject != null)
			{
				gameObject.SetActive(active);
			}
		}

		public static List<string> GetChildNames(Transform parent)
		{
			List<string> list = new List<string>();
			if (parent != null)
			{
				// Cpp2IL inlined List<string>.Add here (version bump / resize /
				// items[size]=name / size++), reproduced by list.Add.
				for (int num = 0; num < parent.childCount; num++)
				{
					Transform child = parent.GetChild(num);
					if ((object)child != null)
					{
						string name = child.name;
						list.Add(name);
					}
				}
			}
			return list;
		}

		public static GameObject FindDescendantByName(Transform parent, string name)
		{
			if (!(parent != null))
			{
				return null;
			}
			Transform[] componentsInChildren = parent.GetComponentsInChildren<Transform>(includeInactive: true);
			if (componentsInChildren != null)
			{
				for (int num = 0; num < componentsInChildren.Length; num++)
				{
					if ((object)componentsInChildren[num] != null && componentsInChildren[num].name == name)
					{
						return componentsInChildren[num].gameObject;
					}
				}
			}
			return null;
		}
	}
}

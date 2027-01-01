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
				for (int i = 0; i < parent.childCount; i++)
				{
					Transform child = parent.GetChild(i);
					if (child != null && child.name == name)
					{
						return child.gameObject;
					}
				}
			}
			return null;
		}

		public static GameObject FindDirectChildStartsWith(Transform parent, string prefix)
		{
			if (parent != null)
			{
				for (int i = 0; i < parent.childCount; i++)
				{
					Transform child = parent.GetChild(i);
					if (child == null)
					{
						continue;
					}
					string name = child.name;
					if (name == prefix)
					{
						return child.gameObject;
					}
					if (prefix == null || name == null || name.Length <= prefix.Length + 1 || !name.StartsWith(prefix) || name[prefix.Length] != '_')
					{
						continue;
					}
					bool allDigits = true;
					for (int j = prefix.Length + 1; j < name.Length; j++)
					{
						char c = name[j];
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
			return null;
		}

		public static void ActivateOnlyChild(Transform parent, string targetName)
		{
			if (!(parent != null))
			{
				return;
			}
			for (int i = 0; i < parent.childCount; i++)
			{
				Transform child = parent.GetChild(i);
				child.gameObject.SetActive(child.name == targetName);
			}
		}

		public static void DeactivateAllChildren(Transform parent)
		{
			if (!(parent != null))
			{
				return;
			}
			for (int i = 0; i < parent.childCount; i++)
			{
				parent.GetChild(i).gameObject.SetActive(value: false);
			}
		}

		public static void SetChildActive(Transform parent, string childName, bool active)
		{
			GameObject gameObject = null;
			if (parent != null)
			{
				for (int i = 0; i < parent.childCount; i++)
				{
					Transform child = parent.GetChild(i);
					if (child.name == childName)
					{
						gameObject = child.gameObject;
						break;
					}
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
				for (int i = 0; i < parent.childCount; i++)
				{
					Transform child = parent.GetChild(i);
					if (child != null)
					{
						list.Add(child.name);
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
				for (int i = 0; i < componentsInChildren.Length; i++)
				{
					Transform transform = componentsInChildren[i];
					if (transform != null && transform.name == name)
					{
						return transform.gameObject;
					}
				}
			}
			return null;
		}
	}
}

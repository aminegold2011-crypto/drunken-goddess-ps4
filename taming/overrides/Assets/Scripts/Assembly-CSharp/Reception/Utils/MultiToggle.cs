using System;
using System.Collections.Generic;
using UnityEngine;

namespace Reception.Utils
{
	public class MultiToggle
	{
		public Transform parent;

		public MultiToggle(Transform parent)
		{
			this.parent = parent;
		}

		public void Set(string name, bool active)
		{
			GameObject gameObject = FindChildByMatch(name);
			if (!(gameObject == null))
			{
				gameObject.SetActive(active);
				return;
			}
			string name2 = parent.name;
			string message = "[MultiToggle] '" + name + "' not found in '" + name2 + "'";
			Debug.LogWarning(message);
		}

		public bool IsActive(string name)
		{
			GameObject gameObject = FindChildByMatch(name);
			if (gameObject == null)
			{
				return false;
			}
			return gameObject.activeSelf;
		}

		private GameObject FindChildByMatch(string name)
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
					string childName = child.name;
					if (childName == name)
					{
						return child.gameObject;
					}
					if (childName != null && name != null && childName.Length > name.Length + 1 && childName.StartsWith(name) && childName[name.Length] == '_')
					{
						int num = name.Length + 1;
						while (num < childName.Length)
						{
							char c = childName[num];
							if (c < '0' || c > '9')
							{
								break;
							}
							num++;
						}
						if (num >= childName.Length)
						{
							return child.gameObject;
						}
					}
				}
			}
			return null;
		}

		public void SetAll(bool active)
		{
			if (!(parent != null))
			{
				return;
			}
			for (int i = 0; i < parent.childCount; i++)
			{
				Transform child = parent.GetChild(i);
				child.gameObject.SetActive(active);
			}
		}

		public List<string> GetActiveNames()
		{
			List<string> list = new List<string>();
			if (parent != null)
			{
				for (int i = 0; i < parent.childCount; i++)
				{
					Transform child = parent.GetChild(i);
					if (child != null && child.gameObject != null && child.gameObject.activeSelf)
					{
						list.Add(child.name);
					}
				}
			}
			return list;
		}

		public List<string> GetAllNames()
		{
			List<string> list = new List<string>();
			if (parent != null)
			{
				for (int i = 0; i < parent.childCount; i++)
				{
					Transform child = parent.GetChild(i);
					list.Add(child.name);
				}
			}
			return list;
		}
	}
}

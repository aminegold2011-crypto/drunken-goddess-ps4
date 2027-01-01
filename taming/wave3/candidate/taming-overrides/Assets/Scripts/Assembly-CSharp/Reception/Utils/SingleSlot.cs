using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;

namespace Reception.Utils
{
	public class SingleSlot
	{
		public Transform parent;

		public bool allowEmpty;

		public HashSet<string> excludePrefixes;

		public string CurrentName { get; private set; }

		public SingleSlot(Transform parent, bool allowEmpty = false)
		{
			excludePrefixes = new HashSet<string>();
			this.parent = parent;
			this.allowEmpty = allowEmpty;
		}

		public SingleSlot WithExclude(string prefix)
		{
			excludePrefixes.Add(prefix);
			return this;
		}

		private bool IsExcluded(string childName)
		{
			foreach (string prefix in excludePrefixes)
			{
				if (childName == prefix)
				{
					return true;
				}
				if (childName.Length > prefix.Length + 1 && childName.StartsWith(prefix) && childName[prefix.Length] == '_')
				{
					bool allDigits = true;
					for (int i = prefix.Length + 1; i < childName.Length; i++)
					{
						char c = childName[i];
						if (c < '0' || c > '9')
						{
							allDigits = false;
							break;
						}
					}
					if (allDigits)
					{
						return true;
					}
				}
			}
			return false;
		}

		public void Set(string name)
		{
			if (!(parent != null))
			{
				return;
			}
			bool found = false;
			for (int i = 0; i < parent.childCount; i++)
			{
				Transform child = parent.GetChild(i);
				if (IsExcluded(child.name))
				{
					continue;
				}
				bool flag = NameMatches(child.name, name);
				child.gameObject.SetActive(flag);
				if (flag)
				{
					found = true;
				}
			}
			if (!found)
			{
				string message = "[SingleSlot] '" + name + "' not found in '" + parent.name + "'";
				Debug.LogWarning(message);
			}
			else
			{
				CurrentName = name;
			}
		}

		public static bool NameMatches(string actual, string target)
		{
			if (actual == target)
			{
				return true;
			}
			if (actual.Length > target.Length + 1 && actual.StartsWith(target) && actual[target.Length] == '_')
			{
				for (int i = target.Length + 1; i < actual.Length; i++)
				{
					char c = actual[i];
					if (c < '0' || c > '9')
					{
						return false;
					}
				}
				return true;
			}
			return false;
		}

		public void Clear()
		{
			if (allowEmpty)
			{
				for (int i = 0; i < parent.childCount; i++)
				{
					Transform child = parent.GetChild(i);
					if (!IsExcluded(child.name))
					{
						child.gameObject.SetActive(false);
					}
				}
				CurrentName = null;
			}
			else
			{
				string message = "[SingleSlot] '" + parent.name + "' cannot be empty";
				Debug.LogWarning(message);
			}
		}

		public void DetectCurrent()
		{
			CurrentName = null;
			for (int i = 0; i < parent.childCount; i++)
			{
				Transform child = parent.GetChild(i);
				if (!IsExcluded(child.name) && child.gameObject.activeSelf)
				{
					CurrentName = child.name;
					break;
				}
			}
		}

		public List<string> GetAllNames()
		{
			List<string> list = new List<string>();
			if (parent != null)
			{
				for (int i = 0; i < parent.childCount; i++)
				{
					list.Add(parent.GetChild(i).name);
				}
			}
			return list;
		}
	}
}

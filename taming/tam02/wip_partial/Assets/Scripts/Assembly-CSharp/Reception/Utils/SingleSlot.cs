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
			HashSet<string> hashSet = (HashSet<string>)(object)new HashSet<object>();
			excludePrefixes = hashSet;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			this.parent = parent;
			this.allowEmpty = allowEmpty;
		}

		public SingleSlot WithExclude(string prefix)
		{
			if (excludePrefixes != null)
			{
				bool flag = excludePrefixes.Add(prefix);
				return this;
			}
			return (SingleSlot)(object)new NullReferenceException();
		}

		private unsafe bool IsExcluded(string childName)
		{
			//IL_000e: Expected Obj, but got Ref
			//IL_0085: Expected Obj, but got I4
			HashSet<object>.Enumerator enumerator2 = default;
			HashSet<object>.Enumerator enumerator = ((HashSet<object>)(&enumerator2)).GetEnumerator();
			HashSet<object>.Enumerator enumerator3 = default;
			string text = default;
			while (true)
			{
				IL_01da:
				if (enumerator3.MoveNext())
				{
					if (childName != text)
					{
						if (childName == null)
						{
							throw new NullReferenceException();
						}
						if (text == null)
						{
							break;
						}
						object obj = text.Length + 1;
						if (childName.Length <= (nint)obj || !childName.StartsWith(text))
						{
							continue;
						}
						char c = childName[text.Length];
						if (c != '_')
						{
							continue;
						}
						int num = text.Length + 1;
						while (num < childName.Length)
						{
							char c2 = childName[num];
							if (c2 >= '0')
							{
								char c3 = childName[num];
								if (c3 <= '9')
								{
									num++;
									continue;
								}
							}
							goto IL_01da;
						}
					}
					((HashSet<string>.Enumerator*)(&enumerator3))->Dispose();
					return true;
				}
				((HashSet<string>.Enumerator*)(&enumerator3))->Dispose();
				return false;
			}
			throw new NullReferenceException();
		}

		public void Set(string name)
		{
			//IL_0044: Expected Obj, but got I4
			//IL_00ff: Expected Obj, but got I4
			if (!(parent != null))
			{
				return;
			}
			Transform transform = parent;
			int num = 0;
			object obj = 0;
			int num2 = 0;
			while (true)
			{
				int childCount = transform.childCount;
				if (num >= childCount)
				{
					break;
				}
				Transform child = parent.GetChild(num2);
				string name2 = child.name;
				if (!IsExcluded(name2))
				{
					string name3 = child.name;
					bool flag = NameMatches(name3, name);
					GameObject gameObject = child.gameObject;
					gameObject.SetActive(flag);
					if (flag)
					{
						obj = 1;
					}
				}
				transform = parent;
				num2++;
				num = num2;
			}
			if (obj == null)
			{
				string name4 = parent.name;
				string message = "[SingleSlot] '" + name + "' not found in '" + name4 + "'";
				Debug.LogWarning(message);
			}
			else
			{
				CurrentName = name;
			}
		}

		public static bool NameMatches(string actual, string target)
		{
			//IL_017b: Expected I4, but got Obj
			//IL_006c: Expected Obj, but got I4
			if (!(actual != target))
			{
				goto IL_0167;
			}
			if (actual != null && target != null)
			{
				object obj = target.Length + 1;
				if (actual.Length > (nint)obj && actual.StartsWith(target))
				{
					char c = actual[target.Length];
					if (c == '_')
					{
						int num = target.Length;
						while (true)
						{
							num++;
							if (num >= actual.Length)
							{
								break;
							}
							char c2 = actual[num];
							if (c2 >= '0')
							{
								char c3 = actual[num];
								if (c3 <= '9')
								{
									continue;
								}
							}
							goto IL_0161;
						}
						goto IL_0167;
					}
				}
				goto IL_0161;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0161:
			return false;
			IL_0167:
			return true;
		}

		public void Clear()
		{
			if (allowEmpty)
			{
				int num = 0;
				int num2 = 0;
				Transform transform = parent;
				while (true)
				{
					int childCount = transform.childCount;
					if (num >= childCount)
					{
						break;
					}
					Transform child = parent.GetChild(num2);
					string name = child.name;
					if (!IsExcluded(name))
					{
						GameObject gameObject = child.gameObject;
						gameObject.SetActive(value: false);
					}
					transform = parent;
					num2++;
					num = num2;
				}
				CurrentName = null;
			}
			else
			{
				string name2 = parent.name;
				string message = "[SingleSlot] '" + name2 + "' cannot be empty";
				Debug.LogWarning(message);
			}
		}

		public void DetectCurrent()
		{
			//IL_005b: Expected I4, but got Obj
			//IL_00d2: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d7: Expected Obj, but got Unknown
			CurrentName = null;
			Transform transform = parent;
			string text = null;
			string text2 = null;
			while (true)
			{
				int childCount = transform.childCount;
				if ((nint)text >= childCount)
				{
					break;
				}
				Transform child = parent.GetChild((int)text2);
				string name = child.name;
				if (!IsExcluded(name))
				{
					GameObject gameObject = child.gameObject;
					if (gameObject.activeSelf)
					{
						string name2 = child.name;
						CurrentName = name2;
						break;
					}
				}
				transform = parent;
				text2++;
				text = text2;
			}
		}

		public List<string> GetAllNames()
		{
			List<string> list = new List<string>();
			if (parent != null)
			{
				Transform transform = parent;
				int num = 0;
				int num2 = 0;
				int num3 = default;
				while (true)
				{
					int childCount = transform.childCount;
					if (num >= childCount)
					{
						break;
					}
					Transform child = parent.GetChild(num2);
					string name = child.name;
					int version = list._version + 1;
					list._version = version;
					string[] items = list._items;
					if (list._size >= items.Length)
					{
						((List<object>)(object)list).AddWithResize((object)name);
					}
					else
					{
						int size = list._size + 1;
						list._size = size;
						if (list._size >= items.Length)
						{
							return (List<string>)(object)new IndexOutOfRangeException();
						}
						items[num3] = name;
					}
					transform = parent;
					num2++;
					num = num2;
				}
			}
			return list;
		}
	}
}

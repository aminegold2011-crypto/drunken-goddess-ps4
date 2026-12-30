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
				bool flag = (object)parent == null;
				int num = 0;
				int num2 = 0;
				if (flag)
				{
					goto IL_0112;
				}
				while (true)
				{
					int childCount = parent.childCount;
					if (num >= childCount)
					{
						break;
					}
					Transform child = parent.GetChild(num2);
					if ((object)child != null)
					{
						string name2 = child.name;
						if (name2 != name)
						{
							num2++;
							num = num2;
							continue;
						}
						return child.gameObject;
					}
					goto IL_0112;
				}
			}
			return null;
			IL_0112:
			return (GameObject)(object)new NullReferenceException();
		}

		public static GameObject FindDirectChildStartsWith(Transform parent, string prefix)
		{
			//IL_0128: Expected Obj, but got I4
			if (parent != null)
			{
				bool flag = (object)parent == null;
				int num = 0;
				int num2 = 0;
				if (flag)
				{
					goto IL_0254;
				}
				while (true)
				{
					int childCount = parent.childCount;
					if (num >= childCount)
					{
						break;
					}
					Transform child = parent.GetChild(num2);
					if ((object)child != null)
					{
						string name = child.name;
						if (name != prefix)
						{
							if (name == null || prefix == null)
							{
								goto IL_0254;
							}
							object obj = prefix.Length + 1;
							if (name.Length <= (nint)obj || !name.StartsWith(prefix))
							{
								goto IL_021d;
							}
							char c = name[prefix.Length];
							if (c != '_')
							{
								goto IL_021d;
							}
							int num3 = prefix.Length;
							while (true)
							{
								num3++;
								if (num3 >= name.Length)
								{
									break;
								}
								char c2 = name[num3];
								if (c2 >= '0')
								{
									char c3 = name[num3];
									if (c3 <= '9')
									{
										continue;
									}
								}
								goto IL_021d;
							}
						}
						return child.gameObject;
					}
					goto IL_0254;
					IL_021d:
					num2++;
					num = num2;
				}
			}
			return null;
			IL_0254:
			return (GameObject)(object)new NullReferenceException();
		}

		public static void ActivateOnlyChild(Transform parent, string targetName)
		{
			if (!(parent != null))
			{
				return;
			}
			int num = 0;
			int num2 = 0;
			while (true)
			{
				int childCount = parent.childCount;
				if (num < childCount)
				{
					Transform child = parent.GetChild(num2);
					GameObject gameObject = child.gameObject;
					string name = child.name;
					bool active = name == targetName;
					gameObject.SetActive(active);
					num2++;
					num = num2;
					continue;
				}
				break;
			}
		}

		public static void DeactivateAllChildren(Transform parent)
		{
			if (!(parent != null))
			{
				return;
			}
			int num = 0;
			int num2 = 0;
			while (true)
			{
				int childCount = parent.childCount;
				if (num < childCount)
				{
					Transform child = parent.GetChild(num2);
					GameObject gameObject = child.gameObject;
					gameObject.SetActive(value: false);
					num2++;
					num = num2;
					continue;
				}
				break;
			}
		}

		public static void SetChildActive(Transform parent, string childName, bool active)
		{
			//IL_00c7: Expected Obj, but got I4
			bool flag = parent != null;
			UnityEngine.Object obj = null;
			if (flag)
			{
				UnityEngine.Object obj2 = null;
				int num = 0;
				while (true)
				{
					int childCount = parent.childCount;
					bool flag2 = (nint)obj2 >= childCount;
					obj = null;
					if (!flag2)
					{
						Transform child = parent.GetChild(num);
						string name = child.name;
						if (name != childName)
						{
							num++;
							obj2 = (UnityEngine.Object)num;
							continue;
						}
						GameObject gameObject = child.gameObject;
						obj = gameObject;
						break;
					}
					break;
				}
			}
			if (obj != null)
			{
				((GameObject)obj).SetActive(active);
			}
		}

		public static List<string> GetChildNames(Transform parent)
		{
			List<string> list = new List<string>();
			if (parent != null)
			{
				bool flag = (object)parent == null;
				int num = 0;
				int num2 = 0;
				if (flag)
				{
					goto IL_01a7;
				}
				int num3 = default;
				while (true)
				{
					int childCount = parent.childCount;
					if (num >= childCount)
					{
						break;
					}
					Transform child = parent.GetChild(num2);
					if ((object)child != null)
					{
						string name = child.name;
						if (list != null)
						{
							int version = list._version + 1;
							list._version = version;
							string[] items = list._items;
							if (list._items != null)
							{
								if (list._size >= items.Length)
								{
									((List<object>)(object)list).AddWithResize((object)name);
									num2++;
									num = num2;
								}
								else
								{
									int size = list._size + 1;
									list._size = size;
									items[num3] = name;
									num2++;
									num = num2;
								}
								continue;
							}
						}
					}
					goto IL_01a7;
				}
			}
			return list;
			IL_01a7:
			return (List<string>)(object)new NullReferenceException();
		}

		public static GameObject FindDescendantByName(Transform parent, string name)
		{
			//IL_0068: Expected Obj, but got I4
			//IL_0071: Expected Obj, but got I4
			//IL_00e8: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ed: Expected Obj, but got Unknown
			if (!(parent != null))
			{
				goto IL_0115;
			}
			if ((object)parent != null)
			{
				Transform[] componentsInChildren = parent.GetComponentsInChildren<Transform>(includeInactive: true);
				bool flag = componentsInChildren == null;
				object obj = 0;
				object obj2 = 0;
				if (!flag)
				{
					while ((nint)obj < componentsInChildren.Length)
					{
						if ((object)componentsInChildren[obj2] != null)
						{
							string name2 = componentsInChildren[obj2].name;
							if (name2 != name)
							{
								obj2++;
								obj = obj2;
								continue;
							}
							return componentsInChildren[obj2].gameObject;
						}
						goto IL_0124;
					}
					goto IL_0115;
				}
			}
			goto IL_0124;
			IL_0124:
			return (GameObject)(object)new NullReferenceException();
			IL_0115:
			return null;
		}
	}
}

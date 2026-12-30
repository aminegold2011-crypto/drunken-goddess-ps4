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
			//IL_0063: Expected I4, but got Obj
			GameObject gameObject = FindChildByMatch(name);
			bool flag = gameObject != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)gameObject != null)
			{
				return gameObject.activeSelf;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private GameObject FindChildByMatch(string name)
		{
			//IL_012b: Expected Obj, but got I4
			if (parent != null)
			{
				Transform transform = parent;
				bool flag = (object)parent == null;
				int num = 0;
				int num2 = 0;
				if (flag)
				{
					goto IL_0280;
				}
				while (true)
				{
					int childCount = transform.childCount;
					if (num >= childCount)
					{
						break;
					}
					Transform child;
					if ((object)parent != null)
					{
						child = parent.GetChild(num2);
						if ((object)child != null)
						{
							string name2 = child.name;
							if (!(name2 != name))
							{
								goto IL_0264;
							}
							if (name2 != null && name != null)
							{
								object obj = name.Length + 1;
								if (name2.Length > (nint)obj && name2.StartsWith(name))
								{
									char c = name2[name.Length];
									if (c == '_')
									{
										int num3 = name.Length;
										while (true)
										{
											num3++;
											if (num3 >= name2.Length)
											{
												break;
											}
											char c2 = name2[num3];
											if (c2 >= '0')
											{
												char c3 = name2[num3];
												if (c3 <= '9')
												{
													continue;
												}
											}
											goto IL_0220;
										}
										goto IL_0264;
									}
								}
								goto IL_0220;
							}
						}
					}
					goto IL_0280;
					IL_0264:
					return child.gameObject;
					IL_0220:
					transform = parent;
					num2++;
					if ((object)parent != null)
					{
						num = num2;
						continue;
					}
					goto IL_0280;
				}
			}
			return null;
			IL_0280:
			return (GameObject)(object)new NullReferenceException();
		}

		public void SetAll(bool active)
		{
			if (!(parent != null))
			{
				return;
			}
			Transform transform = parent;
			int num = 0;
			int num2 = 0;
			while (true)
			{
				int childCount = transform.childCount;
				if (num < childCount)
				{
					Transform child = parent.GetChild(num2);
					GameObject gameObject = child.gameObject;
					gameObject.SetActive(active);
					transform = parent;
					num2++;
					num = num2;
					continue;
				}
				break;
			}
		}

		public List<string> GetActiveNames()
		{
			List<string> list = new List<string>();
			if (parent != null)
			{
				Transform transform = parent;
				bool flag = (object)parent == null;
				int num = 0;
				int num2 = 0;
				if (flag)
				{
					goto IL_01ae;
				}
				while (true)
				{
					int childCount = transform.childCount;
					if (num >= childCount)
					{
						break;
					}
					if ((object)parent != null)
					{
						Transform child = parent.GetChild(num2);
						if ((object)child != null)
						{
							GameObject gameObject = child.gameObject;
							if ((object)gameObject != null)
							{
								if (gameObject.activeSelf)
								{
									string name = child.name;
									if (list == null)
									{
										goto IL_01ae;
									}
									list.Add(name);
								}
								transform = parent;
								num2++;
								if ((object)parent != null)
								{
									num = num2;
									continue;
								}
							}
						}
					}
					goto IL_01ae;
				}
			}
			return list;
			IL_01ae:
			return (List<string>)(object)new NullReferenceException();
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

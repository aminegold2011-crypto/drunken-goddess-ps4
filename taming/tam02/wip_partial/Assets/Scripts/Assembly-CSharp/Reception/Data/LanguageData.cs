using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;

namespace Reception.Data
{
	[CreateAssetMenu(fileName = "Lang_New", menuName = "Reception/Language Data")]
	public class LanguageData : ScriptableObject
	{
		[Serializable]
		public class Entry
		{
			public string key;

			[TextArea(1, 4)]
			public string value;
		}

		public LangCode language;

		[Tooltip("TMP font for this language (select)")]
		public Font fontAsset;

		[Tooltip("Key-Translation Mapping")]
		public List<Entry> entries;

		private Dictionary<string, string> cache;

		public string Get(string key)
		{
			if (cache == null)
			{
				BuildCache();
			}
			if (cache != null)
			{
				bool flag = ((Dictionary<object, object>)(object)cache).TryGetValue((object)key, out object value);
				bool flag2 = !flag;
				object result = null;
				if (!flag2)
				{
					result = value;
				}
				return (string)result;
			}
			return (string)(object)new NullReferenceException();
		}

		private unsafe void BuildCache()
		{
			//IL_0053: Expected VT, but got Ref
			//IL_0072: Expected Obj, but got I
			//IL_00d7: Expected Obj, but got I
			//IL_0119: Expected Obj, but got I
			List<Entry> list = entries;
			Dictionary<string, string> dictionary = (Dictionary<string, string>)(object)new Dictionary<object, object>(list._size);
			cache = dictionary;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			object obj = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					bool flag = obj == null;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v177 @ stack_-30+10]");
						if (!string.IsNullOrEmpty((string)0))
						{
							if (obj == null)
							{
								throw new NullReferenceException();
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v177 @ stack_-30+10]");
							if ((nint)0 == 0)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v177 @ stack_-30+10]");
							string key = ((string)0).Trim();
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v177 @ stack_-30+18]");
							bool flag2 = (nint)0 == 0;
							object value = "";
							if (!flag2)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v177 @ stack_-30+18]");
								value = 0;
							}
							((Dictionary<object, object>)(object)cache)[(object)key] = value;
						}
						continue;
					}
					throw new NullReferenceException();
				}
				((List<Entry>.Enumerator*)(&enumerator))->Dispose();
				return;
			}
			throw new NullReferenceException();
		}

		public void RebuildCache()
		{
			BuildCache();
		}

		public LanguageData()
		{
			List<Entry> list = new List<Entry>();
			entries = list;
		}
	}
}

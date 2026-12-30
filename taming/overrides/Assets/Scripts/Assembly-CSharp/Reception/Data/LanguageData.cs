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

		private void BuildCache()
		{
			// Reconstructed from Assembly-CSharp.dll IL (BuildCache @ RVA 0xe03b0):
			// cache = new Dictionary<string,string>(entries.Count); foreach (Entry item in entries)
			// if (!string.IsNullOrEmpty(item.key)) cache[item.key.Trim()] = item.value ?? "";
			// (Cpp2IL lost the Entry field loads from the enumerator local; its
			// NullReferenceException blocks are the inlined null derefs of item.key.)
			List<Entry> list = entries;
			cache = new Dictionary<string, string>(list.Count);
			foreach (Entry item in list)
			{
				if (!string.IsNullOrEmpty(item.key))
				{
					string key = item.key.Trim();
					string value = item.value ?? "";
					cache[key] = value;
				}
			}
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

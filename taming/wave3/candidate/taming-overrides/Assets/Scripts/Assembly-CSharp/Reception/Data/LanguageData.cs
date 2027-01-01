using System;
using System.Collections.Generic;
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
				if (cache.TryGetValue(key, out string value))
				{
					return value;
				}
				return null;
			}
			return null;
		}

		private void BuildCache()
		{
			List<Entry> list = entries;
			Dictionary<string, string> dictionary = new Dictionary<string, string>(list.Count);
			cache = dictionary;
			foreach (Entry item in entries)
			{
				if (item == null || string.IsNullOrEmpty(item.key))
				{
					continue;
				}
				string key = item.key.Trim();
				string value = item.value ?? "";
				cache[key] = value;
			}
		}

		public void RebuildCache()
		{
			BuildCache();
		}

		public LanguageData()
		{
			entries = new List<Entry>();
		}
	}
}

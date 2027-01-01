using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

// Reconstructed from the recovered Assembly-CSharp.dll
// (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation):
//   EnsureLoaded 0x62834, GetText(string) 0x62abc, FindRecentKey 0x62d4c,
//   MatchesTemplate 0x62ea8, GetText(string,int) 0x6323c, GetCurrentFont 0x63358,
//   GetFont 0x63390, ParseCsv 0x6357c, GetLogMessage 0x63d10,
//   add/remove_OnLanguageChanged 0x63d50/0x63e70, UpdateAllTexts 0x63f90, .cctor 0x64058.
//
// HYPOTHESIS notes (Cpp2IL lost the operand/array loads at these sites):
//   - GetText(string): the dictionary value is a string[] indexed by the saved
//     language; the lifted IL lost both the array Length and the element load
//     ("Unmanaged memory load ... +18 / +20+lang*8"). Restored as
//     `values != null && (uint)language < (uint)values.Length` and
//     `ArinHonorific.Apply(values[language], language)`; the lost
//     `TryGetValue` out value is that array.
//   - recentTexts is capped at 32 entries (the lifted `count > 32` constant is
//     present at IL_0197); when the resolved text differs from the key the pair
//     (key, text) is appended and the oldest entry removed once over the cap.
//   - FindRecentKey scans recentTexts backwards (newest first) and returns the
//     first key whose template matches the line; the lifted IL lost the list
//     indexer calls (unresolved method at 0x181007A10) and the tuple field extraction
//     ("psrldq xmm0,8").
//   - MatchesTemplate: template == line returns true; otherwise the first and
//     last "{0}" positions are located, the trailing text after the last "{0}"
//     has one Korean particle stripped (longest-first table below), and the line
//     must start with the prefix before the first "{0}" and end with the
//     stripped suffix (Ordinal).
//   - GetCurrentFont: the lifted body loads PlayerPrefs "Language" (default 0)
//     then hits "Jump target not found in method: 0x18056D3E0" instead of the
//     call; restored as `GetFont(language)`.
//   - UpdateAllTexts: the OnLanguageChanged invocation is an unresolved
//     indirect call; restored as a direct null-checked invoke.
//   - ParseCsv: standard quote-aware CSV parser driven by the lifted state
//     machine (BOM skip, doubled quotes, CRLF/LF row ends, trailing flush).
public static class LanguageManager
{
	private const string CsvResourcePath = "Localization/MassageTexts";

	private const string FontsResourcePath = "Localization/LocalizationFonts";

	private const int MaxRecentTexts = 32;

	private static Dictionary<string, string[]> textDatabase;

	private static LocalizationFonts fontsAsset;

	private static bool fontsLoaded;

	private static readonly List<(string key, string text)> recentTexts;

	public static event Action OnLanguageChanged;

	private static void EnsureLoaded()
	{
		if (textDatabase != null)
		{
			return;
		}
		textDatabase = new Dictionary<string, string[]>();
		TextAsset csv = Resources.Load<TextAsset>(CsvResourcePath);
		if (csv != null)
		{
			List<List<string>> rows = ParseCsv(csv.text);
			for (int i = 1; i < rows.Count; i++)
			{
				List<string> row = rows[i];
				if (row.Count < 6)
				{
					continue;
				}
				string key = row[0].Trim();
				if (string.IsNullOrEmpty(key))
				{
					continue;
				}
				textDatabase[key] = new string[5] { row[1], row[2], row[3], row[4], row[5] };
			}
		}
		else
		{
			Debug.LogError("[LanguageManager] CSV not found: Resources/Localization/MassageTexts.csv");
		}
	}

	public static string GetText(string key)
	{
		int language = PlayerPrefs.GetInt("Language", 0);
		string text;
		if (string.IsNullOrEmpty(key))
		{
			text = key;
		}
		else
		{
			EnsureLoaded();
			if (textDatabase.TryGetValue(key, out string[] values) && language >= 0 && values != null && language < values.Length)
			{
				text = ArinHonorific.Apply(values[language], language);
			}
			else
			{
				text = key;
			}
		}
		if (text != key)
		{
			recentTexts.Add((key, text));
			if (recentTexts.Count > MaxRecentTexts)
			{
				recentTexts.RemoveAt(0);
			}
		}
		return text;
	}

	public static string FindRecentKey(string line)
	{
		if (string.IsNullOrEmpty(line))
		{
			return null;
		}
		for (int i = recentTexts.Count - 1; i >= 0; i--)
		{
			string key = recentTexts[i].key;
			if (MatchesTemplate(key, line))
			{
				return key;
			}
		}
		return null;
	}

	private static bool MatchesTemplate(string template, string line)
	{
		if (template == line)
		{
			return true;
		}
		if (template == null)
		{
			return false;
		}
		int first = template.IndexOf("{0}", StringComparison.Ordinal);
		if (first < 0)
		{
			return false;
		}
		int last = template.LastIndexOf("{0}", StringComparison.Ordinal);
		string suffix = template.Substring(last + "{0}".Length);
		string[] particles = new string[12]
		{
			"으로", "이랑", "로", "랑", "을", "를",
			"이", "가", "은", "는", "과", "와"
		};
		for (int i = 0; i < particles.Length; i++)
		{
			string particle = particles[i];
			if (suffix.StartsWith(particle, StringComparison.Ordinal))
			{
				suffix = suffix.Substring(particle.Length);
				break;
			}
		}
		string prefix = template.Substring(0, first);
		if (line == null)
		{
			return false;
		}
		if (!line.StartsWith(prefix, StringComparison.Ordinal))
		{
			return false;
		}
		return line.EndsWith(suffix, StringComparison.Ordinal);
	}

	public static string GetText(string key, int language)
	{
		if (string.IsNullOrEmpty(key))
		{
			return key;
		}
		EnsureLoaded();
		if (textDatabase == null)
		{
			return key;
		}
		if (!textDatabase.TryGetValue(key, out string[] values) || language < 0 || values == null)
		{
			return key;
		}
		if (language >= values.Length)
		{
			return key;
		}
		return ArinHonorific.Apply(values[language], language);
	}

	public static Font GetCurrentFont()
	{
		int language = PlayerPrefs.GetInt("Language", 0);
		return GetFont(language);
	}

	public static Font GetFont(int language)
	{
		if (!fontsLoaded)
		{
			fontsAsset = Resources.Load<LocalizationFonts>(FontsResourcePath);
			fontsLoaded = true;
		}
		if (fontsAsset == null || fontsAsset.fonts == null || language < 0)
		{
			return null;
		}
		Font[] fonts = fontsAsset.fonts;
		if (language >= fonts.Length)
		{
			return null;
		}
		return fonts[language];
	}

	public static List<List<string>> ParseCsv(string text)
	{
		List<List<string>> rows = new List<List<string>>();
		List<string> row = new List<string>();
		StringBuilder field = new StringBuilder();
		if (text == null)
		{
			return rows;
		}
		int i = 0;
		if (text.Length > 0 && text[0] == '\ufeff')
		{
			i = 1;
		}
		int next = i + 1;
		bool inQuotes = false;
		while (i < text.Length)
		{
			char c = text[i];
			if (!inQuotes)
			{
				if (c == '"')
				{
					inQuotes = true;
					i++;
					next++;
				}
				else if (c == ',')
				{
					row.Add(field.ToString());
					field.Length = 0;
					i++;
					next++;
				}
				else if (c == '\r' || c == '\n')
				{
					if (c == '\r' && next < text.Length && text[next] == '\n')
					{
						i++;
						next++;
					}
					row.Add(field.ToString());
					field.Length = 0;
					rows.Add(row);
					row = new List<string>();
					i++;
					next++;
				}
				else
				{
					field.Append(c);
					i++;
					next++;
				}
			}
			else if (c == '"')
			{
				if (next < text.Length && text[next] == '"')
				{
					field.Append('"');
					i += 2;
					next += 2;
				}
				else
				{
					inQuotes = false;
					i++;
					next++;
				}
			}
			else
			{
				field.Append(c);
				i++;
				next++;
			}
		}
		if (field.Length > 0 || row.Count > 0)
		{
			row.Add(field.ToString());
			rows.Add(row);
		}
		return rows;
	}

	public static string GetLogMessage(string key, params object[] args)
	{
		return string.Format(GetText(key), args);
	}

	public static void UpdateAllTexts()
	{
		LocalizedText[] texts = UnityEngine.Object.FindObjectsByType<LocalizedText>(FindObjectsSortMode.None);
		for (int i = 0; i < texts.Length; i++)
		{
			texts[i].UpdateText();
		}
		if (OnLanguageChanged != null)
		{
			OnLanguageChanged();
		}
	}

	static LanguageManager()
	{
		recentTexts = new List<(string, string)>();
	}
}

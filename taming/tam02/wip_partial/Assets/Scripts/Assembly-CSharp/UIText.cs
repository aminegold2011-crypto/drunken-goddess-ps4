using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;

public static class UIText
{
	private const string CsvResourcePath = "Localization/UITexts";

	private const int English = 1;

	private const int Korean = 2;

	private static Dictionary<string, string[]> table;

	public static int Language
	{
		get
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EE8]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			return PlayerPrefs.GetInt("Language", 1);
		}
	}

	private static void EnsureLoaded()
	{
		if (table != null)
		{
			return;
		}
		Dictionary<string, string[]> dictionary = new Dictionary<string, string[]>();
		table = dictionary;
		TextAsset textAsset = Resources.Load<TextAsset>("Localization/UITexts");
		if (textAsset != null)
		{
			string text = textAsset.text;
			List<List<string>> list = LanguageManager.ParseCsv(text);
			int num = 1;
			for (int num2 = 1; num2 < list._size; num2 = num)
			{
				List<string> list2 = list[num];
				if (list2._size >= 6)
				{
					string text2 = list2[0];
					string text3 = text2.Trim();
					if (text3.Length != 0)
					{
						string text4 = list2[1];
						string text5 = list2[2];
						string text6 = list2[3];
						string text7 = list2[4];
						string text8 = list2[5];
						string[] value = new string[5] { text4, text5, text6, text7, text8 };
						((Dictionary<object, object>)(object)table)[(object)text3] = value;
					}
				}
				num++;
			}
		}
		else
		{
			Debug.LogError("[UIText] Missing text table: Resources/Localization/UITexts.csv");
		}
	}

	public static string Get(string key)
	{
		//IL_0111: Expected Obj, but got I
		//IL_0122: Expected Obj, but got I
		//IL_016c: Expected Obj, but got I
		//IL_019e: Expected Obj, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EE8]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		int num = PlayerPrefs.GetInt("Language", 1);
		object value;
		string result;
		if (!string.IsNullOrEmpty(key))
		{
			EnsureLoaded();
			if (table == null)
			{
				goto IL_0200;
			}
			bool flag = ((Dictionary<object, object>)(object)table).TryGetValue((object)key, out value);
			bool flag2 = !flag;
			result = key;
			if (!flag2)
			{
				int num2;
				if (num >= 0)
				{
					if (value == null)
					{
						goto IL_0200;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v90 @ stack_8_v4 (System.Object)+18]");
					bool flag3 = (nint)num < (nint)0;
					num2 = num;
					if (flag3)
					{
						goto IL_0213;
					}
				}
				num2 = 1;
				goto IL_0213;
			}
		}
		else
		{
			result = "";
		}
		return result;
		IL_0213:
		if (value != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v90 @ stack_8_v4 (System.Object)+20+v130 @ rdi_v4 (System.Int32)*8]");
			string text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v90 @ stack_8_v4 (System.Object)+20+v130 @ rdi_v4 (System.Int32)*8]");
			if (string.IsNullOrEmpty((string)0))
			{
				if (value == null)
				{
					goto IL_0200;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v90 @ stack_8_v4 (System.Object)+28]");
				text = (string)0;
			}
			if (string.IsNullOrEmpty(text))
			{
				if (value == null)
				{
					goto IL_0200;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v90 @ stack_8_v4 (System.Object)+30]");
				text = (string)0;
			}
			if (text != null)
			{
				return text.Replace("\\n", "\n");
			}
		}
		goto IL_0200;
		IL_0200:
		return (string)(object)new NullReferenceException();
	}

	public static string Get(string key, int language)
	{
		//IL_00db: Expected Obj, but got I
		//IL_00ec: Expected Obj, but got I
		//IL_0136: Expected Obj, but got I
		//IL_0168: Expected Obj, but got I
		object value;
		if (!string.IsNullOrEmpty(key))
		{
			EnsureLoaded();
			if (table == null)
			{
				goto IL_01af;
			}
			if (((Dictionary<object, object>)(object)table).TryGetValue((object)key, out value))
			{
				int num;
				if (language >= 0)
				{
					if (value == null)
					{
						goto IL_01af;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ stack_8_v3 (System.Object)+18]");
					bool flag = (nint)language < (nint)0;
					num = language;
					if (flag)
					{
						goto IL_01bd;
					}
				}
				num = 1;
				goto IL_01bd;
			}
			return key;
		}
		return "";
		IL_01af:
		return (string)(object)new NullReferenceException();
		IL_01bd:
		if (value != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ stack_8_v3 (System.Object)+20+v163 @ rdi_v5 (System.Int32)*8]");
			string text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ stack_8_v3 (System.Object)+20+v163 @ rdi_v5 (System.Int32)*8]");
			if (string.IsNullOrEmpty((string)0))
			{
				if (value == null)
				{
					goto IL_01af;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ stack_8_v3 (System.Object)+28]");
				text = (string)0;
			}
			if (string.IsNullOrEmpty(text))
			{
				if (value == null)
				{
					goto IL_01af;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ stack_8_v3 (System.Object)+30]");
				text = (string)0;
			}
			if (text != null)
			{
				return text.Replace("\\n", "\n");
			}
		}
		goto IL_01af;
	}

	public static bool Has(string key)
	{
		//IL_0053: Expected I4, but got Obj
		if (!string.IsNullOrEmpty(key))
		{
			EnsureLoaded();
			if (table != null)
			{
				return table.ContainsKey(key);
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
		return false;
	}

	public static string Format(string key, params object[] args)
	{
		//IL_0111: Expected Obj, but got I
		//IL_0122: Expected Obj, but got I
		//IL_016c: Expected Obj, but got I
		//IL_019e: Expected Obj, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6EE8]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		int num = PlayerPrefs.GetInt("Language", 1);
		object value;
		string format;
		if (!string.IsNullOrEmpty(key))
		{
			EnsureLoaded();
			if (table == null)
			{
				goto IL_0208;
			}
			bool flag = ((Dictionary<object, object>)(object)table).TryGetValue((object)key, out value);
			bool flag2 = !flag;
			format = key;
			if (!flag2)
			{
				int num2;
				if (num >= 0)
				{
					if (value == null)
					{
						goto IL_0208;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ stack_8_v4 (System.Object)+18]");
					bool flag3 = (nint)num < (nint)0;
					num2 = num;
					if (flag3)
					{
						goto IL_022c;
					}
				}
				num2 = 1;
				goto IL_022c;
			}
		}
		else
		{
			format = "";
		}
		goto IL_0216;
		IL_0208:
		return (string)(object)new NullReferenceException();
		IL_022c:
		if (value != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ stack_8_v4 (System.Object)+20+v102 @ rdi_v5 (System.Int32)*8]");
			string text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ stack_8_v4 (System.Object)+20+v102 @ rdi_v5 (System.Int32)*8]");
			if (string.IsNullOrEmpty((string)0))
			{
				if (value == null)
				{
					goto IL_0208;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ stack_8_v4 (System.Object)+28]");
				text = (string)0;
			}
			if (string.IsNullOrEmpty(text))
			{
				if (value == null)
				{
					goto IL_0208;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ stack_8_v4 (System.Object)+30]");
				text = (string)0;
			}
			if (text != null)
			{
				string text2 = text.Replace("\\n", "\n");
				format = text2;
				goto IL_0216;
			}
		}
		goto IL_0208;
		IL_0216:
		return string.Format(format, args);
	}

	public static void Reload()
	{
		table = null;
	}
}

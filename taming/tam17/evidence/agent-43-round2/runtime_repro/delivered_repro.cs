
#nullable disable
using System;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

Repro.Tests.Run();

namespace UnityEngine
{
    public class TextAsset { public string text; public TextAsset(string t) { text = t; } }
    public static class Resources
    {
        public static Dictionary<string, TextAsset> Assets = new Dictionary<string, TextAsset>();
        public static T Load<T>(string path) where T : class
        {
            if (Assets.TryGetValue(path, out TextAsset a)) return a as T;
            return null;
        }
    }
    public static class Debug { public static void LogWarning(object o) { Console.WriteLine("[warn] " + o); } }
}

namespace Repro
{
    public static class OpeningStageScript
    {
		private class Row : Dictionary<string, string>
		{
			public Row()
				: base((IEqualityComparer<string>)StringComparer.OrdinalIgnoreCase)
			{
			}

			public string Get(string column)
			{
				// HYPOTHESIS: Cpp2IL lost the out-value load (compiled to `result = null`); Row extends
				// Dictionary<string, string> so a plain TryGetValue returning the stored value is recovered.
				if (TryGetValue(column, out string value))
				{
					return value;
				}
				return "";
			}
		}

		public static bool ShakesOnEntry(string dialogueFile, string member)
		{
			Dictionary<string, Row> dictionary = Load(dialogueFile);
			if (dictionary != null && ((Dictionary<object, object>)(object)dictionary).TryGetValue((object)"0", out object value))
			{
				if (value != null)
				{
					string text = ((Row)value).Get("Effect");
					string value2 = member + ":shake";
					if (text != null)
					{
						int num = text.IndexOf(value2, StringComparison.OrdinalIgnoreCase);
						int num2 = num >> 31;
						return (byte)(num2 ^ 1) != 0;
					}
				}
				throw new NullReferenceException();
			}
			return false;
		}

		private static Dictionary<string, Row> Load(string file)
		{
			Dictionary<string, Row> dictionary = LoadStageFile(file);
			if (dictionary == null)
			{
				return LoadColumns(file);
			}
			return dictionary;
		}

		private static Dictionary<string, Row> LoadStageFile(string file)
		{
			string path = "Dialogue/" + file + "_stage";
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			Dictionary<string, Row> dictionary;
			if (textAsset != null)
			{
				string text = textAsset.text;
				string[] array = text.Split('\n');
				if (array.Length != 0)
				{
					if (array.Length <= 0)
					{
						goto IL_036d;
					}
					List<string> list = ParseLine(array[0]);
					int num = 0;
					for (int num2 = 0; num2 < list.Count; num2 = num)
					{
						string text2 = list[num];
						string value = text2.TrimStart('\ufeff');
						((List<object>)(object)list)[num] = value;
						num++;
					}
					int num3 = ((List<object>)(object)list).IndexOf((object)"Line");
					if (num3 >= 0)
					{
						dictionary = new Dictionary<string, Row>(StringComparer.OrdinalIgnoreCase);
						for (int obj = 1; obj < array.Length; obj++)
						{
							if ((nint)obj < array.Length)
							{
								string value2 = array[obj].Trim();
								if (string.IsNullOrEmpty(value2))
								{
									continue;
								}
								if ((nint)obj < array.Length)
								{
									List<string> list2 = ParseLine(array[obj]);
									string text3 = Cell(list2, num3);
									string text4 = text3.Replace(" ", "");
									if (text4.Length != 0)
									{
										char c = text4[0];
										if (char.IsDigit(c))
										{
											Row value3 = MakeRow(list, list2);
											((Dictionary<object, object>)(object)dictionary)[(object)text4] = value3;
										}
									}
									continue;
								}
							}
							goto IL_036d;
						}
						goto IL_03a1;
					}
					string message = "[OpeningStage] " + file + "_stage.csv needs a \"Line\" column";
					Debug.LogWarning(message);
				}
			}
			dictionary = null;
			goto IL_03a1;
			IL_03a1:
			return dictionary;
			IL_036d:
			return (Dictionary<string, Row>)(object)new IndexOutOfRangeException();
		}

		private static Dictionary<string, Row> LoadColumns(string file)
		{
			string path = "Dialogue/" + file;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (!(textAsset != null))
			{
				goto IL_0219;
			}
			Dictionary<string, Row> dictionary;
			if ((object)textAsset != null)
			{
				string text = textAsset.text;
				if (text != null)
				{
					string[] array = text.Split('\n');
					if (array != null)
					{
						if (array.Length == 0)
						{
							goto IL_0219;
						}
						List<string> header = ParseLine(array[0]);
						dictionary = new Dictionary<string, Row>();
						int num = 0;
						int num2 = 0;
						int num3;
						for (int obj = 1; obj < array.Length; obj++, num = num3)
						{
							if (array[obj] != null)
							{
								string value = array[obj].Trim();
								bool flag = string.IsNullOrEmpty(value);
								num3 = num;
								if (flag)
								{
									continue;
								}
								num3 = num + 1;
								string key = num2.ToString();
								List<string> fields = ParseLine(array[obj]);
								Row value2 = MakeRow(header, fields);
								if (dictionary != null)
								{
									((Dictionary<object, object>)(object)dictionary)[(object)key] = value2;
									num2 = num;
									continue;
								}
							}
							goto IL_0247;
						}
						goto IL_0276;
					}
				}
			}
			goto IL_0247;
			IL_0276:
			return dictionary;
			IL_0219:
			dictionary = null;
			goto IL_0276;
			IL_0247:
			return (Dictionary<string, Row>)(object)new NullReferenceException();
		}

		private static Row MakeRow(List<string> header, List<string> fields)
		{
			Row row = new Row();
			bool flag = header == null;
			int num = 0;
			int num2 = 0;
			if (!flag)
			{
				while (true)
				{
					if (num2 < header.Count)
					{
						string text = header[num];
						if (text == null)
						{
							break;
						}
						string text2 = text.Trim();
						if (text2 == null)
						{
							break;
						}
						string text3 = text2.TrimStart('\ufeff');
						if (text3 == null)
						{
							break;
						}
						if (text3.Length > 0 && text3 != "Line")
						{
							string value = Cell(fields, num);
							if (row == null)
							{
								break;
							}
							((Dictionary<object, object>)(object)row)[(object)text3] = value;
						}
						num++;
						num2 = num;
						continue;
					}
					return row;
				}
			}
			return (Row)(object)new NullReferenceException();
		}

		private static string Cell(List<string> f, int i)
		{
			if (i >= 0)
			{
				if (f != null)
				{
					if (i >= f.Count)
					{
						goto IL_0086;
					}
					string text = f[i];
					if (text != null)
					{
						return text.Trim();
					}
				}
				return (string)(object)new NullReferenceException();
			}
			goto IL_0086;
			IL_0086:
			return "";
		}

		private static List<string> ParseLine(string line)
		{
			List<string> list = new List<string>();
			StringBuilder stringBuilder = new StringBuilder();
			bool inQuotes = false;
			int i = 0;
			while (i < line.Length)
			{
				char c = line[i];
				if (!inQuotes)
				{
					if (c == '"')
					{
						inQuotes = true;
						i++;
						continue;
					}
					if (c == ',')
					{
						list.Add(stringBuilder.ToString().Trim());
						stringBuilder.Length = 0;
						i++;
						continue;
					}
					if (c == '\r')
					{
						i++;
						continue;
					}
					stringBuilder.Append(c);
					i++;
					continue;
				}
				if (c == '"')
				{
					if (i + 1 < line.Length && line[i + 1] == '"')
					{
						stringBuilder.Append('"');
						i += 2;
						continue;
					}
					inQuotes = false;
					i++;
					continue;
				}
				stringBuilder.Append(c);
				i++;
			}
			list.Add(stringBuilder.ToString().Trim());
			return list;
		}
    }

    public static class Tests
    {
        static void Test(string name, Action a)
        {
            Console.Write(name + ": ");
            try { a(); }
            catch (Exception e) { Console.WriteLine("THREW " + e.GetType().FullName + ": " + e.Message); }
        }

        public static void Run()
        {
            UnityEngine.Resources.Assets["Dialogue/stage1_stage"] = new UnityEngine.TextAsset("Line,Effect,Say\n0,Arin:shake,Hello\n");
            UnityEngine.Resources.Assets["Dialogue/stage2"] = new UnityEngine.TextAsset("Line,Effect,Say\n0,Arin:shake,Hello\n1,Arin:shake,Two\n2,Jan:shake,Three\n");
            Test("A ShakesOnEntry(stage1, LoadStageFile path)", () => Console.WriteLine("result=" + OpeningStageScript.ShakesOnEntry("stage1", "Arin")));
            Test("B ShakesOnEntry(stage2, LoadColumns fallback)", () => Console.WriteLine("result=" + OpeningStageScript.ShakesOnEntry("stage2", "Arin")));
            Test("C ShakesOnEntry(missing)", () => Console.WriteLine("result=" + OpeningStageScript.ShakesOnEntry("missing", "Arin")));
            var flags = System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Static;
            var lc = typeof(OpeningStageScript).GetMethod("LoadColumns", flags);
            var ls = typeof(OpeningStageScript).GetMethod("LoadStageFile", flags);
            Test("D LoadColumns(stage2, 3 data rows) keys", () => {
                var d = (System.Collections.IDictionary)lc.Invoke(null, new object[] { "stage2" });
                var keys = new List<string>();
                foreach (var k in d.Keys) keys.Add(k.ToString());
                keys.Sort();
                Console.WriteLine("keys=[" + string.Join(",", keys) + "] count=" + d.Count);
            });
            Test("E LoadStageFile(stage1, 1 data row) keys", () => {
                var d = (System.Collections.IDictionary)ls.Invoke(null, new object[] { "stage1" });
                var keys = new List<string>();
                foreach (var k in d.Keys) keys.Add(k.ToString());
                keys.Sort();
                Console.WriteLine("keys=[" + string.Join(",", keys) + "] count=" + d.Count);
            });
        }
    }
}

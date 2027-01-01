using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   ArinFaceScript::Events (RVA 0x13105c), Apply (0x131138), Num (0x1315c4),
//   Load (0x131654), ParseLine (0x131a1c) and <>c__DisplayClass2_0::<Events>b__0 (0x20dfa0).
// The lifted IL replaces C# null checks with explicit NullReferenceException throws and
// lowers List<T>.Add/Count to raw _size/_version/_items accesses; those are restored to
// idiomatic C# below with the same observable behaviour.
// HYPOTHESIS: in Apply, the lifted IL branches for "blush" (IL_02ec) and "contempt"
// (IL_02e7/IL_02d9) never write the two bool locals (38/39) later passed as
// isBlushing/isContempt to ArinController.SetExpression; the assignments blush=true /
// contempt=true are restored from the parameter names and the string comparisons.
namespace LockerMiniGame
{
	public static class ArinFaceScript
	{
		[CompilerGenerated]
		public sealed class _003C_003Ec__DisplayClass2_0
		{
			public List<string> faces;

			public ArinStandingLook look;

			internal void _003CEvents_003Eb__0(int line)
			{
				if (line < 0)
				{
					return;
				}
				List<string> list = faces;
				if (line >= list.Count)
				{
					return;
				}
				string spec = list[line];
				if (!string.IsNullOrEmpty(spec))
				{
					Apply(look, spec);
				}
			}
		}

		public const string Column = "Face";

		public const int ClosedEye = 7;

		public static Action<int> Events(string dialogueFile, ArinStandingLook look)
		{
			_003C_003Ec__DisplayClass2_0 display = new _003C_003Ec__DisplayClass2_0();
			display.look = look;
			if (display.look != null)
			{
				display.faces = Load(dialogueFile);
				if (display.faces != null)
				{
					return display._003CEvents_003Eb__0;
				}
			}
			return null;
		}

		public static void Apply(ArinStandingLook look, string spec)
		{
			string[] parts = spec.Split('/');
			if (parts.Length < 3)
			{
				return;
			}
			int eyebrowIndex;
			if (!int.TryParse(parts[0].Trim(), out eyebrowIndex))
			{
				eyebrowIndex = 0;
			}
			int eyeIndex;
			if (parts[1].Trim().ToLowerInvariant() == "close")
			{
				eyeIndex = ClosedEye;
			}
			else if (!int.TryParse(parts[1].Trim(), out eyeIndex))
			{
				eyeIndex = 0;
			}
			int mouthIndex;
			if (!int.TryParse(parts[2].Trim(), out mouthIndex))
			{
				mouthIndex = 0;
			}
			bool blush = false;
			bool contempt = false;
			bool showContempt2 = false;
			bool showQuestion = false;
			for (int i = 3; i < parts.Length; i++)
			{
				string option = parts[i].Trim().ToLowerInvariant();
				if (option == "blush")
				{
					blush = true;
				}
				else if (option == "contempt")
				{
					contempt = true;
				}
				else if (option == "contempt2")
				{
					showContempt2 = true;
				}
				else if (option == "question")
				{
					showQuestion = true;
				}
			}
			if (look.expressions != null)
			{
				look.expressions.SetExpression(eyebrowIndex, eyeIndex, mouthIndex, blush, contempt);
			}
			Image contempt2Image = look.Child(ref look.contempt2, "Contempt2");
			ArinStandingLook.Show(contempt2Image, showContempt2);
			Image questionImage = look.Child(ref look.question, "Question");
			ArinStandingLook.Show(questionImage, showQuestion);
		}

		private static int Num(string s)
		{
			int result;
			if (!int.TryParse(s.Trim(), out result))
			{
				return 0;
			}
			return result;
		}

		public static List<string> Load(string file)
		{
			string path = "Dialogue/" + file;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (textAsset == null)
			{
				return null;
			}
			string[] lines = textAsset.text.Split('\n');
			if (lines.Length == 0)
			{
				return null;
			}
			List<string> header = ParseLine(lines[0]);
			int faceColumn = -1;
			for (int i = 0; i < header.Count; i++)
			{
				if (header[i].Trim() == Column)
				{
					faceColumn = i;
				}
			}
			if (faceColumn < 0)
			{
				return null;
			}
			List<string> faces = new List<string>();
			for (int j = 1; j < lines.Length; j++)
			{
				if (string.IsNullOrEmpty(lines[j].Trim()))
				{
					continue;
				}
				List<string> cells = ParseLine(lines[j]);
				string item = ((faceColumn < cells.Count) ? cells[faceColumn].Trim() : "");
				faces.Add(item);
			}
			return faces;
		}

		private static List<string> ParseLine(string line)
		{
			List<string> cells = new List<string>();
			StringBuilder sb = new StringBuilder();
			bool inQuotes = false;
			for (int i = 0; i < line.Length; i++)
			{
				char c = line[i];
				if (!inQuotes)
				{
					if (c == '"')
					{
						inQuotes = true;
					}
					else if (c == ',')
					{
						cells.Add(sb.ToString());
						sb.Length = 0;
					}
					else if (c != '\r')
					{
						sb.Append(c);
					}
					continue;
				}
				if (c == '"')
				{
					if (i + 1 < line.Length && line[i + 1] == '"')
					{
						sb.Append('"');
						i++;
					}
					else
					{
						inQuotes = false;
					}
					continue;
				}
				sb.Append(c);
			}
			cells.Add(sb.ToString());
			return cells;
		}
	}
}

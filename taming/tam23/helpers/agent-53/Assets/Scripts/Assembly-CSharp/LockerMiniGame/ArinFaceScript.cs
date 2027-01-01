using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

// tam23 helper override (agent-53), reconstructed by agent-54 (agent-54/help-tam02, commit aafe3dfe)
// from the recovered Assembly-CSharp.dll IL (sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9,
// Cpp2IL-lifted) and independently re-audited against the fresh ILSpy 11 decompile (ilspy_all):
//   LockerMiniGame.ArinFaceScript::Events (RVA 0x13105c), Apply (0x131138), Num (0x1315c4),
//   Load (0x131654), ParseLine (0x131a1c), <>c__DisplayClass2_0::<Events>b__0 (0x20dfa0).
// The lifted IL lowers List<T>.Count to raw _size and StringBuilder/.ctor artifacts; those are
// restored to idiomatic C# with identical observable behavior.
// The nested closure type is public and Load/Apply keep their public signatures because
// LockerMiniGame/ArinLobbyFlow.cs references ArinFaceScript._003C_003Ec__DisplayClass2_0,
// ArinFaceScript.Load and ArinFaceScript.Apply directly (Cpp2IL inlined-artifact call sites).
// HYPOTHESIS: Apply's lifted IL drops the bool local writes for the "blush"/"contempt" options
// (locals 38/39 are read when calling ArinController.SetExpression(eyebrow, eye, mouth,
// isBlushing, isContempt)); restored as blush=true / contempt=true from the option strings.
// Child(ref Image, string) / Show(Image, bool) mirror the recovered private
// ArinStandingLook.Child/Show bodies (fields contempt2/question) because those methods are
// private in ArinStandingLook and cannot be called from ArinFaceScript.
// HYPOTHESIS: Num's null-argument path and Load/ParseLine's failure returns are lowered by
// Cpp2IL to NullReferenceException/IndexOutOfRangeException cast artifacts (Num returns a
// freshly allocated NRE for null input; Load returns one for missing TextAsset/lines). They
// are restored as throw new NullReferenceException() for Num and null returns for Load,
// preserving the normal-input logic verified against ILSpy 11.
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
				if (line < faces.Count)
				{
					string value = faces[line];
					if (!string.IsNullOrEmpty(value))
					{
						Apply(look, faces[line]);
					}
				}
			}
		}

		public const string Column = "Face";

		public const int ClosedEye = 7;

		public static Action<int> Events(string dialogueFile, ArinStandingLook look)
		{
			_003C_003Ec__DisplayClass2_0 displayClass = new _003C_003Ec__DisplayClass2_0();
			displayClass.look = look;
			if (look != null)
			{
				List<string> faces = Load(dialogueFile);
				displayClass.faces = faces;
				if (faces != null)
				{
					return displayClass._003CEvents_003Eb__0;
				}
			}
			return null;
		}

		public static void Apply(ArinStandingLook look, string spec)
		{
			string[] array = spec.Split('/');
			if (array.Length < 3)
			{
				return;
			}
			int eyebrowIndex;
			if (int.TryParse(array[0].Trim(), out int result))
			{
				eyebrowIndex = result;
			}
			else
			{
				eyebrowIndex = 0;
			}
			int eyeIndex;
			if (array[1].Trim().ToLowerInvariant() == "close")
			{
				eyeIndex = ClosedEye;
			}
			else if (int.TryParse(array[1].Trim(), out result))
			{
				eyeIndex = result;
			}
			else
			{
				eyeIndex = 0;
			}
			int mouthIndex;
			if (int.TryParse(array[2].Trim(), out result))
			{
				mouthIndex = result;
			}
			else
			{
				mouthIndex = 0;
			}
			// HYPOTHESIS: lifted IL drops these two local stores (see header ledger).
			bool blush = false;
			bool contempt = false;
			bool contempt2 = false;
			bool question = false;
			for (int i = 3; i < array.Length; i++)
			{
				string text = array[i].Trim().ToLowerInvariant();
				switch (text)
				{
				case "blush":
					blush = true;
					break;
				case "contempt":
					contempt = true;
					break;
				case "contempt2":
					contempt2 = true;
					break;
				case "question":
					question = true;
					break;
				}
			}
			if (look.expressions != null)
			{
				look.expressions.SetExpression(eyebrowIndex, eyeIndex, mouthIndex, blush, contempt);
			}
			Show(Child(look, ref look.contempt2, "Contempt2"), contempt2);
			Show(Child(look, ref look.question, "Question"), question);
		}

		private static Image Child(ArinStandingLook look, ref Image field, string name)
		{
			if (field == null && look != null)
			{
				Transform transform = look.transform;
				if (transform != null)
				{
					Transform transform2 = transform.Find(name);
					if (transform2 != null)
					{
						field = transform2.GetComponent<Image>();
					}
				}
			}
			return field;
		}

		private static void Show(Image img, bool on)
		{
			if (img != null && img.gameObject.activeSelf != on)
			{
				img.gameObject.SetActive(on);
			}
		}

		// HYPOTHESIS: null path is a lifted NullReferenceException cast artifact (see header).
		private static int Num(string s)
		{
			if (s != null)
			{
				if (int.TryParse(s.Trim(), out int result))
				{
					return result;
				}
				return 0;
			}
			throw new NullReferenceException();
		}

		public static List<string> Load(string file)
		{
			string path = "Dialogue/" + file;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (textAsset == null || textAsset.text == null)
			{
				return null;
			}
			string[] array = textAsset.text.Split('\n');
			if (array.Length == 0)
			{
				return null;
			}
			List<string> header = ParseLine(array[0]);
			if (header == null)
			{
				return null;
			}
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
			for (int j = 1; j < array.Length; j++)
			{
				if (array[j] == null)
				{
					return null;
				}
				if (string.IsNullOrEmpty(array[j].Trim()))
				{
					continue;
				}
				List<string> row = ParseLine(array[j]);
				if (row == null)
				{
					return null;
				}
				string item = ((faceColumn < row.Count) ? row[faceColumn].Trim() : "");
				faces.Add(item);
			}
			return faces;
		}

		private static List<string> ParseLine(string line)
		{
			List<string> fields = new List<string>();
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
						continue;
					}
					if (c == ',')
					{
						fields.Add(sb.ToString());
						sb.Length = 0;
						continue;
					}
					if (c == '\r')
					{
						continue;
					}
					sb.Append(c);
				}
				else
				{
					if (c != '"')
					{
						sb.Append(c);
						continue;
					}
					if (i + 1 < line.Length && line[i + 1] == '"')
					{
						sb.Append('"');
						i++;
						continue;
					}
					inQuotes = false;
				}
			}
			fields.Add(sb.ToString());
			return fields;
		}
	}
}

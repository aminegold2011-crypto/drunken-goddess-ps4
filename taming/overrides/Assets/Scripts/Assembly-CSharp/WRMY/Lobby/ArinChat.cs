using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using UnityEngine;

namespace WRMY.Lobby
{
	public static class ArinChat
	{
		public enum Kind
		{
			Talk = 0,
			Monologue = 1,
			LimitChoice = 2,
			WentHome = 3
		}

		public struct Pick
		{
			public Kind kind;

			public string file;
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass16_0
		{
			public List<string> deltas;

			internal void _003CAffectionEvents_003Eb__0(int line)
			{
				if (line < 0)
				{
					return;
				}
				List<string> list = deltas;
				if (line >= list.Count)
				{
					return;
				}
				string text = list[line];
				string s = text.Trim();
				if (!float.TryParse(s, out var result))
				{
					return;
				}
				if (result == 0f)
				{
					return;
				}
				float num = FertilityCycle.ScaleAffection(result);
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				float num2 = num + nowPlayer.affection;
				if (!(0f > num2))
				{
					if (num2 > 100f)
					{
						num2 = 100f;
					}
				}
				else
				{
					num2 = 0f;
				}
				nowPlayer.affection = num2;
				LobbyUIManager lobbyUIManager = UnityEngine.Object.FindFirstObjectByType<LobbyUIManager>();
				if (lobbyUIManager != null)
				{
					lobbyUIManager.OnBarChanged();
				}
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass17_0
		{
			public string column;

			internal bool _003CLoadColumn_003Eb__0(string h)
			{
				if (h == null)
				{
					throw new NullReferenceException();
				}
				string text = h.Trim();
				return text == column;
			}
		}

		private static readonly string[] Lv1LowMains = new string[1] { "Chat/Arin/1" };

		private const string Lv1LowAgain = "Chat/Arin/2";

		private static readonly string[] Lv1Mains = new string[2] { "Chat/Arin/lv1_1", "Chat/Arin/lv1_2" };

		private const string Lv1Again = "Chat/Arin/lv1_again";

		private static readonly string[] Lv2Mains = new string[3] { "Chat/Arin/lv2_1", "Chat/Arin/lv2_2", "Chat/Arin/lv2_3" };

		public const string LimitMonologue = "Arin/chat_limit";

		public const string EnoughMonologue = "Arin/chat_enough";

		public const string PesterFirst = "Chat/Arin/pester_first";

		public const string PesterAgain = "Chat/Arin/pester_again";

		public const string WentHome = "Chat/Arin/went_home";

		public static Vector2Int WentHomeVisitDays = new Vector2Int(80, 80);

		public static Pick Next(PlayerData p)
		{
			if (p == null)
			{
				throw new NullReferenceException();
			}
			int num = ++p.arinChatCountToday;
			int affectionLevel = MassageState.GetAffectionLevel(p.affection);
			if (affectionLevel > 1)
			{
				if (num == 1)
				{
					return Talk(Main(p, Lv2Mains));
				}
				return new Pick
				{
					kind = Kind.Monologue,
					file = EnoughMonologue
				};
			}
			bool flag = p.affection < 10f;
			if (num == 1)
			{
				return Talk(Main(p, flag ? Lv1LowMains : Lv1Mains));
			}
			if (num == 2)
			{
				return Talk(flag ? Lv1LowAgain : Lv1Again);
			}
			if (p.arinPesterDay != p.daysSinceArinArrived)
			{
				return new Pick
				{
					kind = Kind.LimitChoice,
					file = LimitMonologue
				};
			}
			return new Pick
			{
				kind = Kind.WentHome,
				file = WentHome
			};
		}

		private static Pick Talk(string file)
		{
			return new Pick
			{
				kind = Kind.Talk,
				file = file
			};
		}

		private static string Main(PlayerData p, string[] mains)
		{
			if (p.arinTalkSeen == null)
			{
				p.arinTalkSeen = new List<string>();
			}
			for (int i = 0; i < mains.Length; i++)
			{
				if (p.arinTalkSeen.Contains(mains[i]))
				{
					continue;
				}
				p.arinTalkSeen.Add(mains[i]);
				return mains[i];
			}
			return mains[mains.Length - 1];
		}

		public static Action<int> AffectionEvents(string dialogueFile)
		{
			_003C_003Ec__DisplayClass16_0 CS_0024_003C_003E8__locals = new _003C_003Ec__DisplayClass16_0();
			CS_0024_003C_003E8__locals.deltas = LoadColumn(dialogueFile, "Affection");
			if (CS_0024_003C_003E8__locals.deltas == null)
			{
				return null;
			}
			return CS_0024_003C_003E8__locals._003CAffectionEvents_003Eb__0;
		}

		private static List<string> LoadColumn(string file, string column)
		{
			_003C_003Ec__DisplayClass17_0 CS_0024_003C_003E8__locals = new _003C_003Ec__DisplayClass17_0();
			CS_0024_003C_003E8__locals.column = column;
			string path = "Dialogue/" + file;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (textAsset == null)
			{
				return null;
			}
			List<List<string>> list = LanguageManager.ParseCsv(textAsset.text);
			if (list.Count == 0)
			{
				return null;
			}
			List<string> header = list[0];
			int num = header.FindIndex(CS_0024_003C_003E8__locals._003CLoadColumn_003Eb__0);
			if (num < 0)
			{
				return null;
			}
			List<string> list2 = new List<string>();
			for (int i = 1; i < list.Count; i++)
			{
				List<string> row = list[i];
				if (row.Count == 0 || row.TrueForAll(string.IsNullOrWhiteSpace))
				{
					continue;
				}
				string item = ((num >= row.Count) ? "" : row[num]);
				list2.Add(item);
			}
			return list2;
		}

		public static void ApplyWentHome(PlayerData p)
		{
			p.arinWentHomeDay = p.daysSinceArinArrived;
			int daysLater = UnityEngine.Random.Range(WentHomeVisitDays.x, WentHomeVisitDays.y + 1);
			DataManager.instance.ScheduleNextArinVisit(daysLater);
			p.lastMassageDay = p.daysSinceArinArrived;
			p.affectionAtLastMassage = p.affection;
			p.nextVisitScheduledByMassage = true;
			p.lastMassageResult = "F";
			p.visitDecayApplied = 0;
			p.shopState = 1;
		}
	}
}

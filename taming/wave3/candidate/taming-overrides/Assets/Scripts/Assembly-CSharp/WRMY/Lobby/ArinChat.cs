using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using UnityEngine;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   ArinChat::Next (RVA 0x14db24), Talk (0x14ddec), Main (0x14de18),
//   AffectionEvents (0x14dfa8), LoadColumn (0x14e054), ApplyWentHome (0x14e340),
//   .cctor (0x14e428), <>c__DisplayClass16_0::<AffectionEvents>b__0 (0x21fc30) and
//   <>c__DisplayClass17_0::<LoadColumn>b__0 (0x21fe24).
// HYPOTHESIS: in Next the lifted IL drops the Pick initializer field stores
// (ldstr/ldc.i4 followed by pop + "Unmanaged memory load" notes): the file/kind pairs are
// restored from the constants sequenced in IL: "Arin/chat_enough" + 1 (Monologue),
// "Arin/chat_limit" + 2 (LimitChoice), "Chat/Arin/went_home" + 3 (WentHome), and the
// SelectLow check is the native lowering !(10f < affection) && 10f - affection != 0f
// (equivalent to affection < 10f outside NaN).
// HYPOTHESIS: the lifted .cctor only stores constant 80 into Vector2Int WentHomeVisitDays;
// reconstructed as new Vector2Int(80, 80) so ApplyWentHome's Random.Range(x, y+1) yields
// the constant 80 day delay (ApplyWentHome IL loads static field +0x1C = .y, adds 1).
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
				float result;
				if (!float.TryParse(list[line].Trim(), out result))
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
				if (0f > num2)
				{
					num2 = 0f;
				}
				else if (num2 > 100f)
				{
					num2 = 100f;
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
				return h.Trim() == column;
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
			int chatCount = p.arinChatCountToday + 1;
			p.arinChatCountToday = chatCount;
			int affectionLevel = MassageState.GetAffectionLevel(p.affection);
			if (affectionLevel > 1)
			{
				if (chatCount == 1)
				{
					return Talk(Main(p, Lv2Mains));
				}
				return new Pick
				{
					kind = Kind.Monologue,
					file = EnoughMonologue
				};
			}
			bool selectLow = !(10f < p.affection) && 10f - p.affection != 0f;
			if (chatCount == 1)
			{
				string[] mains = selectLow ? Lv1LowMains : Lv1Mains;
				return Talk(Main(p, mains));
			}
			if (chatCount == 2)
			{
				return Talk(selectLow ? Lv1LowAgain : Lv1Again);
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
			Pick pick = default(Pick);
			pick.file = file;
			pick.kind = Kind.Talk;
			return pick;
		}

		private static string Main(PlayerData p, string[] mains)
		{
			if (p.arinTalkSeen == null)
			{
				p.arinTalkSeen = new List<string>();
			}
			for (int i = 0; i < mains.Length; i++)
			{
				if (!p.arinTalkSeen.Contains(mains[i]))
				{
					p.arinTalkSeen.Add(mains[i]);
					return mains[i];
				}
			}
			return mains[mains.Length - 1];
		}

		public static Action<int> AffectionEvents(string dialogueFile)
		{
			_003C_003Ec__DisplayClass16_0 display = new _003C_003Ec__DisplayClass16_0();
			display.deltas = LoadColumn(dialogueFile, "Affection");
			if (display.deltas != null)
			{
				return display._003CAffectionEvents_003Eb__0;
			}
			return null;
		}

		private static List<string> LoadColumn(string file, string column)
		{
			_003C_003Ec__DisplayClass17_0 display = new _003C_003Ec__DisplayClass17_0();
			display.column = column;
			string path = "Dialogue/" + file;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (textAsset == null)
			{
				return null;
			}
			List<List<string>> rows = LanguageManager.ParseCsv(textAsset.text);
			if (rows.Count == 0)
			{
				return null;
			}
			List<string> header = rows[0];
			int columnIndex = header.FindIndex(display._003CLoadColumn_003Eb__0);
			if (columnIndex < 0)
			{
				return null;
			}
			List<string> result = new List<string>();
			for (int i = 1; i < rows.Count; i++)
			{
				List<string> row = rows[i];
				if (row.Count == 0)
				{
					continue;
				}
				if (row.TrueForAll(string.IsNullOrWhiteSpace))
				{
					continue;
				}
				string item = ((columnIndex < row.Count) ? row[columnIndex] : "");
				result.Add(item);
			}
			return result;
		}

		public static void ApplyWentHome(PlayerData p)
		{
			p.arinWentHomeDay = p.daysSinceArinArrived;
			int maxExclusive = WentHomeVisitDays.y + 1;
			int daysLater = UnityEngine.Random.Range(WentHomeVisitDays.x, maxExclusive);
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

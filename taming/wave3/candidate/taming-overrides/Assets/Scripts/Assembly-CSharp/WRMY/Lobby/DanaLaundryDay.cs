using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp.dll
	// (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation):
	//   DanaLaundryDay.get_Player 0x153cec, ObedienceStage 0x153d78,
	//   IsLaundryDay 0x153e48, IsRestroomDay 0x153f60, RestroomSlot 0x154088,
	//   DanaInLaundryNow 0x15414c, DanaInRestroomNow 0x1541c8, DanaAwayNow 0x154290,
	//   IsLaundryDate 0x1542e4, RestroomRolled 0x154420, LaundryWins 0x1544fc,
	//   Roll 0x1545ac, Start 0x1546c0, OnDestroy 0x15473c, Update 0x1547b0,
	//   Refresh 0x1547c4, OnArrived 0x154af8, TalkToDana 0x154c90,
	//   TalkRoutine 0x154dc0 (+ MoveNext 0x2205b0), ForceToday 0x154e04,
	//   ForceNormal 0x154e78, ForceRestroomNow 0x154f80, ClearForce 0x155058,
	//   ScheduleText 0x15508c, .cctor 0x155508, b__39_0 0x1556c0.
	//
	// HYPOTHESIS notes (Cpp2IL lost operands at these sites):
	//   - ObedienceStage / IsLaundryDate / ScheduleText / RestroomChance display:
	//     the lifted `imul ecx` magic-multiply sequence is signed division by 5
	//     (magic 0x66666667).  Restoring the operand (p.receptionObedienceLevel,
	//     PlayerData offset 264) gives stage = Clamp(level / 5 + 1, 1, 6), which
	//     matches the lifted clamp bounds 1..6 exactly.  The static field read lost
	//     at Il2CppClass<DanaLaundryDay>+0xB8 (static block offset 12) is
	//     RestroomChance.
	//   - Roll: the FNV-1a 32-bit loop (offset basis 2166136261, prime 16777619) is
	//     intact; the final `cvtsi2sd xmm0,rax` was dropped.  The lifted scale is
	//     5.9604645E-08f = 2^-24 and callers require the result in [0,1)
	//     (XwitterFeed.Roll bounds check), so the hash is masked to 24 bits:
	//     (hash & 0xFFFFFF) / 16777216f.
	//   - OnArrived: the dropped MapManager+0x8C load is landryRoom.y (the x
	//     load is visible as MapManager::landryRoom); the squared-distance test
	//     compares against 0.00001f * 0.00001f = 9.9999994E-11f.
	//   - TalkRoutine: the lifted MoveNext stores danaLaundryTalkDay BEFORE
	//     comparing it to daysSinceArinArrived, so the conditional resolves to
	//     AgainDialogue; reproduced verbatim from the lifted IL order.
	//   - Refresh: the `_shopState - 2 == 0` object comparison is the int
	//     comparison `_shopState == 2`; `OnArrived` distance math and
	//     TryGetComponent<Image> come from the lifted IL.
	//   - The compiler-generated <TalkRoutine>d__39 enumerator is reproduced as
	//     a C# iterator (private, referenced only by TalkRoutine).
	public class DanaLaundryDay : MonoBehaviour
	{
		public const string SurpriseDialogue = "Lobby/dana_laundry_surprised";

		public const string TalkDialogue = "Lobby/dana_laundry_talk";

		public const string AgainDialogue = "Lobby/dana_laundry_again";

		public const string TalkSpotKey = "LD_Dana";

		private static readonly int[][] DaysByStage;

		[Tooltip("Dana's SD in the laundry room (shown on her laundry days)")]
		public GameObject laundrySD;

		[Tooltip("Her empty stool at the lobby counter (shown while she is away, and at night after she has gone home)")]
		public GameObject emptyChair;

		public MapManager mapManager;

		public PlayerManager playerManager;

		public DialogueManager dialogueManager;

		public DialogueTrigger dialogueTrigger;

		private static int s_forcedDay;

		private const int ForcedNormal = -2;

		public static float RestroomChance;

		private static int s_forcedRestroomDay;

		private static int s_forcedRestroomSlot;

		private bool _busy;

		private static PlayerData Player
		{
			get
			{
				if (DataManager.instance == null)
				{
					return null;
				}
				return DataManager.instance.nowPlayer;
			}
		}

		public static bool DanaInLaundryNow
		{
			get
			{
				PlayerData player = Player;
				if (player != null && player._shopState != 2)
				{
					return IsLaundryDay(player);
				}
				return false;
			}
		}

		public static bool DanaInRestroomNow
		{
			get
			{
				PlayerData player = Player;
				if (player != null && player._shopState != 2 && IsRestroomDay(player))
				{
					int num = RestroomSlot(player);
					return player._shopState == num;
				}
				return false;
			}
		}

		public static bool DanaAwayNow
		{
			get
			{
				if (DanaInLaundryNow)
				{
					return true;
				}
				return DanaInRestroomNow;
			}
		}

		public static int ObedienceStage(PlayerData p)
		{
			return Mathf.Clamp(p.receptionObedienceLevel / 5 + 1, 1, 6);
		}

		public static bool IsLaundryDay(PlayerData p)
		{
			if (p != null && s_forcedDay != -2)
			{
				if (s_forcedDay == p.daysSinceArinArrived)
				{
					return true;
				}
				if (s_forcedRestroomDay != p.daysSinceArinArrived && IsLaundryDate(p))
				{
					if (RestroomRolled(p))
					{
						return LaundryWins(p);
					}
					return true;
				}
			}
			return false;
		}

		public static bool IsRestroomDay(PlayerData p)
		{
			if (p != null && s_forcedDay != -2 && s_forcedDay != p.daysSinceArinArrived)
			{
				if (s_forcedRestroomDay == p.daysSinceArinArrived)
				{
					return true;
				}
				if (RestroomRolled(p))
				{
					if (IsLaundryDate(p))
					{
						return !LaundryWins(p);
					}
					return true;
				}
			}
			return false;
		}

		public static int RestroomSlot(PlayerData p)
		{
			if (p == null)
			{
				return 0;
			}
			if (s_forcedRestroomDay != p.daysSinceArinArrived)
			{
				float num = Roll(p.daysSinceArinArrived, "dana_restroom_slot");
				return (num >= 0.5f) ? 1 : 0;
			}
			return s_forcedRestroomSlot;
		}

		private static bool IsLaundryDate(PlayerData p)
		{
			int[][] daysByStage = DaysByStage;
			int stage = ObedienceStage(p);
			if (stage - 1 < daysByStage.Length)
			{
				int num = Array.IndexOf(daysByStage[stage - 1], p.currentDay);
				return num >= 0;
			}
			throw new IndexOutOfRangeException();
		}

		private static bool RestroomRolled(PlayerData p)
		{
			if (!(RestroomChance > 0f))
			{
				return false;
			}
			float num = Roll(p.daysSinceArinArrived, "dana_restroom");
			return num < RestroomChance;
		}

		private static bool LaundryWins(PlayerData p)
		{
			float num = Roll(p.daysSinceArinArrived, "dana_laundry_or_restroom");
			return num < 0.5f;
		}

		private static float Roll(int day, string id)
		{
			string text = day.ToString();
			string text2 = id + "#" + text;
			uint hash = 2166136261u;
			int num = 0;
			int num2 = 0;
			while (num < text2.Length)
			{
				char c = text2[num2];
				hash = (uint)((c ^ hash) * 16777619);
				num2++;
				num = num2;
			}
			return (float)(hash & 0xFFFFFF) / 16777216f;
		}

		private void Start()
		{
			if (mapManager != null)
			{
				Action<Vector2> value = OnArrived;
				mapManager.Arrived += value;
			}
			Refresh();
		}

		private void OnDestroy()
		{
			if (mapManager != null)
			{
				Action<Vector2> value = OnArrived;
				mapManager.Arrived -= value;
			}
		}

		private void Update()
		{
			Refresh();
		}

		private void Refresh()
		{
			bool danaInLaundryNow = DanaInLaundryNow;
			bool flag;
			if (danaInLaundryNow)
			{
				flag = true;
			}
			else
			{
				bool danaInRestroomNow = DanaInRestroomNow;
				flag = danaInRestroomNow;
			}
			if (laundrySD != null)
			{
				bool activeSelf = laundrySD.activeSelf;
				if (activeSelf != danaInLaundryNow)
				{
					laundrySD.SetActive(danaInLaundryNow);
				}
			}
			PlayerData player = Player;
			bool flag2 = player == null;
			bool flag3 = false;
			if (!flag2)
			{
				flag3 = player._shopState == 2;
			}
			bool flag4 = flag3 | flag;
			if (emptyChair != null)
			{
				bool activeSelf2 = emptyChair.activeSelf;
				if (activeSelf2 != flag4)
				{
					emptyChair.SetActive(flag4);
				}
			}
			Image image = null;
			if (emptyChair != null && emptyChair.TryGetComponent<Image>(out image))
			{
				bool raycastTarget = image.raycastTarget;
				if (raycastTarget != flag)
				{
					image.raycastTarget = flag;
				}
			}
			if (!flag || !(mapManager != null))
			{
				return;
			}
			if (mapManager.danaSD != null && mapManager.danaSD.activeSelf)
			{
				mapManager.danaSD.SetActive(false);
			}
		}

		private void OnArrived(Vector2 position)
		{
			if (!(mapManager != null))
			{
				return;
			}
			Vector2 vector = position - mapManager.landryRoom;
			float sqrMagnitude = vector.x * vector.x + vector.y * vector.y;
			if (sqrMagnitude >= 0.00001f * 0.00001f || !DanaInLaundryNow)
			{
				return;
			}
			PlayerData player = Player;
			if (player.danaLaundrySeenDay != player.daysSinceArinArrived)
			{
				player.danaLaundrySeenDay = player.daysSinceArinArrived;
				player.danaLaundryCount++;
				if (dialogueTrigger != null)
				{
					dialogueTrigger.Dana_LaundryTalk("Lobby/dana_laundry_surprised", null, snapOut: true);
				}
			}
		}

		public void TalkToDana()
		{
			if (_busy || !DanaInLaundryNow || !(dialogueTrigger != null))
			{
				return;
			}
			if (dialogueManager != null && dialogueManager.IsOpen)
			{
				return;
			}
			StartCoroutine(TalkRoutine());
		}

		private IEnumerator TalkRoutine()
		{
			if (playerManager != null)
			{
				playerManager.ShowPlayer("LD_Dana");
			}
			if (playerManager != null)
			{
				yield return playerManager.WaitUntilArrived();
			}
			PlayerData player = Player;
			if (player != null)
			{
				player.danaLaundryTalkDay = player.daysSinceArinArrived;
				string file = ((player.danaLaundryTalkDay != player.daysSinceArinArrived) ? "Lobby/dana_laundry_talk" : "Lobby/dana_laundry_again");
				if (dialogueTrigger != null)
				{
					dialogueTrigger.Dana_LaundryTalk(file, delegate
					{
						_busy = false;
					}, false);
				}
			}
		}

		public static void ForceToday()
		{
			PlayerData player = Player;
			if (player != null)
			{
				s_forcedDay = player.daysSinceArinArrived;
				s_forcedRestroomDay = -1;
				player.danaLaundrySeenDay = -1;
			}
		}

		public static void ForceNormal()
		{
			s_forcedDay = -2;
			s_forcedRestroomDay = -1;
			MapManager mapManager = UnityEngine.Object.FindAnyObjectByType<MapManager>();
			PlayerData player = Player;
			if (mapManager != null && mapManager.danaSD != null && player != null && player._shopState != 2)
			{
				mapManager.danaSD.SetActive(true);
			}
		}

		public static void ForceRestroomNow()
		{
			PlayerData player = Player;
			if (player != null)
			{
				s_forcedDay = -1;
				s_forcedRestroomDay = player.daysSinceArinArrived;
				s_forcedRestroomSlot = Mathf.Clamp(player._shopState, 0, 1);
			}
		}

		public static void ClearForce()
		{
			s_forcedDay = -1;
			s_forcedRestroomDay = -1;
		}

		public static string ScheduleText()
		{
			PlayerData player = Player;
			if (player == null)
			{
				return "(no save loaded)";
			}
			int num = ObedienceStage(player);
			string[] array = new string[15];
			array[0] = "obedience level ";
			array[1] = player.receptionObedienceLevel.ToString();
			array[2] = " = stage ";
			array[3] = num.ToString();
			array[4] = ": days ";
			array[5] = string.Join(", ", DaysByStage[num - 1]);
			array[6] = " (today is ";
			array[7] = player.currentMonth.ToString();
			array[8] = "/";
			array[9] = player.currentDay.ToString();
			string text;
			if (IsLaundryDay(player))
			{
				text = ", a laundry day";
			}
			else if (IsRestroomDay(player))
			{
				text = ", a restroom day";
			}
			else
			{
				text = ", a normal day";
			}
			array[10] = text;
			array[11] = ")";
			string text2;
			if (IsRestroomDay(player))
			{
				int num2 = RestroomSlot(player);
				string text3 = ((num2 == 0) ? "business opening" : "closing time");
				text2 = " - restroom during " + text3;
			}
			else
			{
				text2 = "";
			}
			array[12] = text2;
			array[13] = " / restroom chance ";
			array[14] = RestroomChance.ToString();
			return string.Concat(array);
		}

		static DanaLaundryDay()
		{
			int[] array = new int[1] { 20 };
			int[] array2 = new int[2] { 10, 20 };
			int[] array3 = new int[3] { 10, 20, 30 };
			int[] array4 = new int[4] { 7, 14, 21, 28 };
			int[] array5 = new int[5] { 6, 12, 18, 24, 30 };
			int[] array6 = new int[6] { 5, 10, 15, 20, 25, 30 };
			DaysByStage = new int[6][] { array, array2, array3, array4, array5, array6 };
			s_forcedDay = -1;
			RestroomChance = 0f;
			s_forcedRestroomDay = -1;
		}
	}
}

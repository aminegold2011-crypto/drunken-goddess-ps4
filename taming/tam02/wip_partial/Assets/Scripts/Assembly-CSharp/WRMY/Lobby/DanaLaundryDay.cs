using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class DanaLaundryDay : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CTalkRoutine_003Ed__39 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaLaundryDay _003C_003E4__this;

			object IEnumerator<object>.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			object IEnumerator.Current
			{
				[DebuggerHidden]
				get
				{
					return _003C_003E2__current;
				}
			}

			[DebuggerHidden]
			public _003CTalkRoutine_003Ed__39(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_0014: Expected I4, but got I8
				//IL_0174: Expected I4, but got I8
				//IL_024f: Expected I4, but got Obj
				//IL_0050: Expected Obj, but got I
				//IL_00c4: Expected Obj, but got I
				//IL_00a8: Expected Obj, but got I
				//IL_0117: Expected Obj, but got I
				//IL_022e: Expected Obj, but got I
				object obj = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						_ = 1;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+38]");
						if ((UnityEngine.Object)0 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+38]");
							if ((nint)0 == 0)
							{
								goto IL_0241;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+38]");
							((PlayerManager)0).ShowPlayer("LD_Dana");
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+38]");
						if (!((UnityEngine.Object)0 != null))
						{
							goto IL_0179;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+38]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+38]");
							IEnumerator enumerator = ((PlayerManager)0).WaitUntilArrived();
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							return true;
						}
					}
					goto IL_0241;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					goto IL_0179;
				}
				goto IL_0233;
				IL_0179:
				PlayerData player = Player;
				if (player != null)
				{
					player.danaLaundryTalkDay = player.daysSinceArinArrived;
					if ((object)_003C_003E4__this != null)
					{
						bool flag = player.danaLaundryTalkDay != player.daysSinceArinArrived;
						string file = "Lobby/dana_laundry_talk";
						if (!flag)
						{
							file = "Lobby/dana_laundry_again";
						}
						Action onEnd = () =>
						{
							_003C_003E4__this._busy = false;
						};
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+48]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+48]");
							((DialogueTrigger)0).Dana_LaundryTalk(file, onEnd);
							goto IL_0233;
						}
					}
				}
				goto IL_0241;
				IL_0233:
				return false;
				IL_0241:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
			}
		}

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
				if (!(DataManager.instance != null))
				{
					return null;
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					return instance.nowPlayer;
				}
				return (PlayerData)(object)new NullReferenceException();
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
				//IL_009c: Expected Obj, but got I4
				PlayerData player = Player;
				if (player != null && player._shopState != 2 && IsRestroomDay(player))
				{
					int num = RestroomSlot(player);
					object obj = player._shopState - num;
					return obj == null;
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
			//IL_00bd: Expected I4, but got Obj
			//IL_0035: Expected Obj, but got I
			//IL_004c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0051: Expected Obj, but got Unknown
			//IL_005e: Expected I4, but got Obj
			if (p != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				nint num = default;
				object obj = num >> 1;
				object obj2 = obj >> 31;
				object obj3 = obj2 + 1;
				int num2 = (int)(obj3 + obj);
				if (num2 >= 1)
				{
					if (num2 > 6)
					{
						num2 = 6;
					}
					return num2;
				}
				return 1;
			}
			NullReferenceException ex = new NullReferenceException();
			return (int)ex;
		}

		public static bool IsLaundryDay(PlayerData p)
		{
			if (p != null && s_forcedDay != -2)
			{
				if (s_forcedDay != p.daysSinceArinArrived)
				{
					if (s_forcedRestroomDay == p.daysSinceArinArrived || !IsLaundryDate(p))
					{
						goto IL_0087;
					}
					if (RestroomRolled(p))
					{
						return LaundryWins(p);
					}
				}
				return true;
			}
			goto IL_0087;
			IL_0087:
			return false;
		}

		public static bool IsRestroomDay(PlayerData p)
		{
			if (p != null && s_forcedDay != -2 && s_forcedDay != p.daysSinceArinArrived)
			{
				if (s_forcedRestroomDay != p.daysSinceArinArrived)
				{
					if (!RestroomRolled(p))
					{
						goto IL_0095;
					}
					if (IsLaundryDate(p))
					{
						bool flag = LaundryWins(p);
						return (byte)((flag ? 1u : 0u) ^ 1u) != 0;
					}
				}
				return true;
			}
			goto IL_0095;
			IL_0095:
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
				bool flag = 0.5f < num;
				float num2 = 0.5f - num;
				bool flag2 = num2 == 0f;
				return (flag | flag2) ? 1 : 0;
			}
			return s_forcedRestroomSlot;
		}

		private static bool IsLaundryDate(PlayerData p)
		{
			//IL_001d: Expected Obj, but got I
			//IL_0034: Unknown result type (might be due to invalid IL or missing references)
			//IL_0039: Expected Obj, but got Unknown
			//IL_009a: Expected Obj, but got I4
			//IL_00a8: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ad: Expected Obj, but got Unknown
			//IL_0121: Expected I4, but got Obj
			//IL_008c: Expected Obj, but got I4
			int[][] daysByStage = DaysByStage;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
			nint num = default;
			object obj = num >> 1;
			object obj2 = obj >> 31;
			object obj3 = obj2 + 1;
			object obj4 = obj3 + obj;
			if ((nint)obj4 >= 1)
			{
				if ((nint)obj4 > 6)
				{
					obj4 = 6;
				}
			}
			else
			{
				obj4 = 1;
			}
			object obj5 = obj4 - 1;
			if ((nint)obj5 < daysByStage.Length)
			{
				int num2 = Array.IndexOf(daysByStage[obj5], p.currentDay);
				int num3 = num2 >> 31;
				return (byte)(num3 ^ 1) != 0;
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (byte)(int)ex != 0;
		}

		private static bool RestroomRolled(PlayerData p)
		{
			//IL_00a9: Expected I4, but got Obj
			if (!(RestroomChance > 0f))
			{
				return false;
			}
			if (p != null)
			{
				float num = Roll(p.daysSinceArinArrived, "dana_restroom");
				bool flag = RestroomChance < num;
				float num2 = RestroomChance - num;
				bool flag2 = num2 == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private static bool LaundryWins(PlayerData p)
		{
			//IL_0086: Expected I4, but got Obj
			if (p != null)
			{
				float num = Roll(p.daysSinceArinArrived, "dana_laundry_or_restroom");
				bool flag = 0.5f < num;
				float num2 = 0.5f - num;
				bool flag2 = num2 == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private static float Roll(int day, string id)
		{
			//IL_00ee: Expected Obj, but got I8
			//IL_0070: Unknown result type (might be due to invalid IL or missing references)
			//IL_0075: Expected I4, but got Unknown
			//IL_0083: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6D94]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = default;
			string text = num.ToString();
			string text2 = id + "#" + text;
			object obj = 2166136261L;
			int num2 = 0;
			int num3 = 0;
			while (num2 < text2.Length)
			{
				char c = text2[num3];
				int num4 = c ^ obj;
				obj = num4 * 16777619;
				num3++;
				num2 = num3;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm0,rax\"");
			return 0f * 5.9604645E-08f;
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
			//IL_00ff: Expected Obj, but got I4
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
				object obj = player._shopState - 2;
				bool flag4 = obj == null;
				flag3 = flag4;
			}
			bool flag5 = flag3 | flag;
			if (emptyChair != null)
			{
				bool activeSelf2 = emptyChair.activeSelf;
				if (activeSelf2 != flag5)
				{
					emptyChair.SetActive(flag5);
				}
			}
			if (emptyChair != null && emptyChair.TryGetComponent<Image>(out var component))
			{
				bool raycastTarget = component.raycastTarget;
				if (raycastTarget != flag)
				{
					component.raycastTarget = flag;
				}
			}
			if (!flag || !(this.mapManager != null))
			{
				return;
			}
			MapManager mapManager = this.mapManager;
			if (mapManager.danaSD != null)
			{
				MapManager mapManager2 = this.mapManager;
				if (mapManager2.danaSD.activeSelf)
				{
					MapManager mapManager3 = this.mapManager;
					mapManager3.danaSD.SetActive(value: false);
				}
			}
		}

		private void OnArrived(Vector2 position)
		{
			//IL_0044: Expected Obj, but got VT
			//IL_0054: Unknown result type (might be due to invalid IL or missing references)
			//IL_0059: Expected Obj, but got Unknown
			//IL_0089: Invalid comparison between F4 and Obj
			if (!(this.mapManager != null))
			{
				return;
			}
			MapManager mapManager = this.mapManager;
			object obj = position - mapManager.landryRoom;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v64 @ rax_v5 (MapManager)+8C]");
			object obj3 = default;
			object obj2 = obj3 - 0;
			object obj4 = obj * obj;
			object obj5 = obj2 * obj2;
			object obj6 = obj5 + obj4;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6) || !DanaInLaundryNow)
			{
				return;
			}
			PlayerData player = Player;
			if (player.danaLaundrySeenDay != player.daysSinceArinArrived)
			{
				player.danaLaundrySeenDay = player.daysSinceArinArrived;
				int danaLaundryCount = player.danaLaundryCount + 1;
				player.danaLaundryCount = danaLaundryCount;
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
			if (this.dialogueManager != null)
			{
				DialogueManager dialogueManager = this.dialogueManager;
				if (dialogueManager.isDialogue)
				{
					return;
				}
			}
			_003CTalkRoutine_003Ed__39 obj = new _003CTalkRoutine_003Ed__39(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CTalkRoutine_003Ed__39))]
		private IEnumerator TalkRoutine()
		{
			_003CTalkRoutine_003Ed__39 obj = new _003CTalkRoutine_003Ed__39(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public static void ForceToday()
		{
			//IL_0052: Expected I4, but got I8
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
			//IL_00df: Expected I4, but got I8
			//IL_00ed: Expected I4, but got I8
			s_forcedDay = -2;
			s_forcedRestroomDay = -1;
			MapManager mapManager = UnityEngine.Object.FindAnyObjectByType<MapManager>();
			PlayerData player = Player;
			if (mapManager != null && mapManager.danaSD != null && player != null && player._shopState != 2)
			{
				mapManager.danaSD.SetActive(value: true);
			}
		}

		public static void ForceRestroomNow()
		{
			//IL_0080: Expected I4, but got I8
			PlayerData player = Player;
			if (player == null)
			{
				return;
			}
			s_forcedDay = -1;
			s_forcedRestroomDay = player.daysSinceArinArrived;
			int num = player._shopState;
			if (player._shopState >= 0)
			{
				if (num > 1)
				{
					num = 1;
				}
			}
			else
			{
				num = 0;
			}
			s_forcedRestroomSlot = num;
		}

		public static void ClearForce()
		{
			//IL_0018: Expected I4, but got I8
			//IL_0026: Expected I4, but got I8
			s_forcedDay = -1;
			s_forcedRestroomDay = -1;
		}

		public unsafe static string ScheduleText()
		{
			//IL_005f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0064: Expected Obj, but got Unknown
			//IL_00cf: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d4: Expected I4, but got Unknown
			//IL_0181: Expected Obj, but got I4
			//IL_01d9: Unknown result type (might be due to invalid IL or missing references)
			//IL_01de: Expected I4, but got Unknown
			//IL_0223: Unknown result type (might be due to invalid IL or missing references)
			//IL_0228: Expected I4, but got Unknown
			//IL_03a8: Expected I, but got Obj
			//IL_0452: Expected Ref, but got F4
			PlayerData player = Player;
			if (player != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul ecx\"");
				object obj2 = default;
				object obj = obj2 >> 1;
				object obj3 = obj >> 31;
				object obj4 = obj3 + 1;
				object obj5 = obj4 + obj;
				if ((nint)obj5 < 1 || (nint)obj5 > 6)
				{
				}
				string[] array = new string[15];
				if (array != null)
				{
					array[0] = "obedience level ";
					int num = player + 264;
					string text = ((int*)num)->ToString();
					array[1] = text;
					array[2] = " = stage ";
					int num2 = default;
					string text2 = num2.ToString();
					array[3] = text2;
					array[4] = ": days ";
					int[][] daysByStage = DaysByStage;
					if (DaysByStage != null)
					{
						object obj6 = num2 - 1;
						string text3 = string.Join(", ", daysByStage[obj6]);
						array[5] = text3;
						array[6] = " (today is ";
						int num3 = player + 28;
						string text4 = ((int*)num3)->ToString();
						array[7] = text4;
						array[8] = "/";
						int num4 = player + 32;
						string text5 = ((int*)num4)->ToString();
						array[9] = text5;
						object obj7;
						if (IsLaundryDay(player))
						{
							obj7 = ", a laundry day";
						}
						else
						{
							bool flag = IsRestroomDay(player);
							bool flag2 = !flag;
							obj7 = ", a normal day";
							if (!flag2)
							{
								obj7 = ", a restroom day";
							}
						}
						array[10] = (string)obj7;
						array[11] = ")";
						string text7;
						if (IsRestroomDay(player))
						{
							int num5 = RestroomSlot(player);
							bool flag3 = num5 == 0;
							string text6 = "business opening";
							if (!flag3)
							{
								text6 = "closing time";
							}
							text7 = " - restroom during " + text6;
						}
						else
						{
							text7 = "";
						}
						array[12] = text7;
						array[13] = " / restroom chance ";
						nint num6 = (nint)typeof(DanaLaundryDay);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v651 @ rcx_v41 (Il2CppClass<WRMY.Lobby.DanaLaundryDay>)+B8]");
						float num7 = 0f + 12f;
						string text8 = ((float*)num7)->ToString();
						array[14] = text8;
						return string.Concat(array);
					}
				}
				return (string)(object)new NullReferenceException();
			}
			return "(no save loaded)";
		}

		static DanaLaundryDay()
		{
			//IL_017f: Expected I4, but got I8
			//IL_0197: Expected I4, but got I8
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

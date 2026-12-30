using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;

namespace WRMY.Lobby
{
	public static class EroUnlocks
	{
		private enum NoticeAt
		{
			Now = 0,
			Lobby = 1
		}

		private class MassageWatcher : MonoBehaviour
		{
			private void Update()
			{
				//IL_0057: Expected Obj, but got I
				//IL_0068: Invalid comparison between F4 and I
				UnityEngine.Object obj = MassageStateManager.Instance;
				if (!(MassageStateManager.Instance != null))
				{
					return;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rbx_v1 (UnityEngine.Object)+20]");
				if ((nint)0 == 0)
				{
					return;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rbx_v1 (UnityEngine.Object)+20]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v102 @ rax_v8+20]");
				if (!(100f > 0f))
				{
					PlayerData player = Player;
					if (player != null && !IsUnlockedInSave(player, "ero_secret"))
					{
						Unlock(player, "ero_secret", NoticeAt.Now);
					}
					enabled = false;
				}
			}
		}

		[CompilerGenerated]
		private sealed class _003CLobbyArrived_003Ed__34 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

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
			public _003CLobbyArrived_003Ed__34(int _003C_003E1__state)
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
				//IL_0074: Expected I4, but got I8
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					WaitForSeconds waitForSeconds = new WaitForSeconds(1.5f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					PlayerData player = Player;
					if (player != null)
					{
						Scene activeScene = SceneManager.GetActiveScene();
						Scene scene = default;
						string name = scene.name;
						if (name == "Lobby")
						{
							CheckLobbyUnlocks(player);
							ProcessLobbyNotices();
							if (MeasureBody.AllMaxed(player))
							{
								Unlock(player, "lewd_body", NoticeAt.Now);
							}
						}
					}
				}
				return false;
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

		public const string MeasureUpper = "measure_upper";

		public const string MeasureLower = "measure_lower";

		public const string EroSecret = "ero_secret";

		public const string HStatus1 = "h_status1";

		public const string HStatus2 = "h_status2";

		public const string Fertility = "fertility";

		public const string LewdBody = "lewd_body";

		public const int HStatus2AffectionLevel = 4;

		public const int FertilityDays = 30;

		public const int FertilityMassages = 4;

		[CompilerGenerated]
		private static Action m_Changed;

		private const float StackStep = 72f;

		private const float StackWindow = 5.5f;

		private static float _lastNoticeTime = -100f;

		private static int _stack;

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

		public static event Action Changed
		{
			[CompilerGenerated]
			add
			{
				//IL_004f: Expected I, but got Obj
				Delegate obj = EroUnlocks.m_Changed;
				Delegate obj4 = default;
				while (true)
				{
					Delegate obj2 = Delegate.Combine(obj, value);
					bool flag = (object)obj2 == null;
					Delegate obj3 = null;
					if (!flag)
					{
						bool flag2 = (object)obj2.GetType() != typeof(Action);
						obj3 = null;
						if (!flag2)
						{
							obj3 = obj2;
						}
						if ((object)obj3 == null)
						{
							break;
						}
					}
					nint num = (nint)typeof(EroUnlocks);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag3 = (object)obj4 != obj;
					obj = obj4;
					if (!flag3)
					{
						return;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
			[CompilerGenerated]
			remove
			{
				//IL_004f: Expected I, but got Obj
				Delegate obj = EroUnlocks.m_Changed;
				Delegate obj4 = default;
				while (true)
				{
					Delegate obj2 = Delegate.Remove(obj, value);
					bool flag = (object)obj2 == null;
					Delegate obj3 = null;
					if (!flag)
					{
						bool flag2 = (object)obj2.GetType() != typeof(Action);
						obj3 = null;
						if (!flag2)
						{
							obj3 = obj2;
						}
						if ((object)obj3 == null)
						{
							break;
						}
					}
					nint num = (nint)typeof(EroUnlocks);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag3 = (object)obj4 != obj;
					obj = obj4;
					if (!flag3)
					{
						return;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			}
		}

		public static bool IsUnlocked(string id)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804EC260");
			object obj = default;
			if (obj == null)
			{
				PlayerData player = Player;
				if (player != null)
				{
					if (!(id != "fertility"))
					{
						return player.fertilityUnlocked;
					}
					if (player.eroUnlocked != null)
					{
						return ((List<object>)(object)player.eroUnlocked).Contains((object)id);
					}
				}
				return false;
			}
			return true;
		}

		public static bool IsUnlockedInSave(PlayerData p, string id)
		{
			if (p != null)
			{
				if (!(id != "fertility"))
				{
					return p.fertilityUnlocked;
				}
				if (p.eroUnlocked != null)
				{
					return ((List<object>)(object)p.eroUnlocked).Contains((object)id);
				}
			}
			return false;
		}

		private static void Unlock(PlayerData p, string id, NoticeAt notice)
		{
			//IL_027b: Expected I, but got Obj
			//IL_01a2: Expected I, but got Obj
			if (p == null)
			{
				return;
			}
			bool flag;
			if (id != "fertility")
			{
				if (p.eroUnlocked == null)
				{
					goto IL_005e;
				}
				flag = ((List<object>)(object)p.eroUnlocked).Contains((object)id);
			}
			else
			{
				flag = p.fertilityUnlocked;
			}
			if (!flag)
			{
				goto IL_005e;
			}
			return;
			IL_005e:
			if (id != "fertility")
			{
				if (p.eroUnlocked == null)
				{
					List<string> eroUnlocked = new List<string>();
					p.eroUnlocked = eroUnlocked;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1800025F0");
				if (notice != NoticeAt.Now)
				{
					if (p.eroNoticePending == null)
					{
						List<string> eroNoticePending = new List<string>();
						p.eroNoticePending = eroNoticePending;
					}
					bool flag2 = ((List<object>)(object)p.eroNoticePending).Contains((object)id);
					nint num = 0;
					if (!flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1800025F0");
						num = 0;
					}
				}
				else
				{
					ShowNotice(id);
					nint num = 0;
				}
			}
			else
			{
				p.fertilityUnlocked = true;
				p.fertilityPageSeen = false;
				Action changed = FertilityCycle.Changed;
				bool flag3 = FertilityCycle.Changed == null;
				nint num = unchecked((nint)null);
				if (!flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v373.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					num = unchecked((nint)null);
				}
			}
			Achievements.Unlock(id);
			Action changed2 = EroUnlocks.m_Changed;
			if (EroUnlocks.m_Changed != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v485.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		public static void NipplesSeen()
		{
			PlayerData player = Player;
			if (player != null)
			{
				player.measureUpperMonth = player.currentMonth;
				player.measureUpperDate = player.currentDay;
				player.measureUpperBoobs = player.boobsS;
				player.measureUpperNipples = player.boobsS;
				player.measureUpperNippleMasturbation = player.nippleMasturbationCount;
				Unlock(player, "measure_upper", NoticeAt.Now);
				Action changed = EroUnlocks.m_Changed;
				if (EroUnlocks.m_Changed != null)
				{
					IntPtr invoke_impl = ((Delegate)changed).invoke_impl;
					IntPtr method = ((Delegate)changed).method;
					IntPtr method_code = ((Delegate)changed).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v113 @ rax_v8 (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
		}

		public static void OnMassageFinished(PlayerData p, string rank)
		{
			if (p != null)
			{
				if (rank != "rage")
				{
					int massageSessionCount = p.massageSessionCount + 1;
					p.massageSessionCount = massageSessionCount;
				}
				CheckLobbyUnlocks(p);
			}
		}

		private static void CheckLobbyUnlocks(PlayerData p)
		{
			//IL_00a5: Expected Obj, but got I4
			RaiseHStatus(p, NoticeAt.Lobby);
			if (!DataManager.IsDemo)
			{
				int affectionLevel = MassageState.GetAffectionLevel(p.affection);
				if (affectionLevel >= 4)
				{
					Unlock(p, "h_status2", NoticeAt.Lobby);
				}
			}
			int num = p.massageSessionCount;
			object obj = p.daysSinceArinArrived - 1;
			if ((nint)obj >= 30)
			{
				if (p.massageSessionCount <= p.fertilityGoodMassages)
				{
					num = p.fertilityGoodMassages;
				}
				if (num >= 4)
				{
					Unlock(p, "fertility", NoticeAt.Lobby);
				}
			}
		}

		public static void RefreshHStatus()
		{
			PlayerData player = Player;
			if (player != null)
			{
				RaiseHStatus(player, NoticeAt.Now);
			}
		}

		private unsafe static void RaiseHStatus(PlayerData p, NoticeAt notice)
		{
			//IL_0219: Expected Obj, but got I4
			//IL_0222: Expected Obj, but got I4
			//IL_008e: Expected Obj, but got I4
			//IL_0231: Expected I, but got Obj
			//IL_00d3: Expected Obj, but got I4
			//IL_0047: Unknown result type (might be due to invalid IL or missing references)
			//IL_004c: Expected Obj, but got Unknown
			//IL_0061: Invalid comparison between F4 and I
			//IL_023f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0244: Expected Obj, but got Unknown
			//IL_0192: Expected Obj, but got I4
			//IL_00ea: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ef: Expected I4, but got Unknown
			//IL_0132: Expected Obj, but got I4
			//IL_0143: Expected Obj, but got I4
			HStatus.Ensure(p);
			object obj = 1;
			object obj2 = 1;
			nint num = default;
			while (true)
			{
				float[] levelAffection = HStatus.LevelAffection;
				if ((nint)obj >= levelAffection.Length)
				{
					break;
				}
				num = (nint)HStatus.LevelAffection;
				object obj3 = obj + 1;
				float affection = p.affection;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v297 @ r8_v4 (Il2CppMethodInfo)+20+v81 @ rbx_v4*4]");
				if (affection < 0f)
				{
					obj3 = obj2;
				}
				obj++;
				obj2 = obj3;
			}
			object obj4 = 0;
			while (p.hsSecurity < (nint)obj2)
			{
				int hsSecurity = p.hsSecurity + 1;
				p.hsSecurity = hsSecurity;
				bool flag = p.hsSecurity >= 4;
				obj4 = 1;
				if (!flag)
				{
					int num2 = p + 452;
					string text = ((int*)num2)->ToString();
					string id = "h_status1." + text;
					QueueNotice(p, id, notice);
					object obj5 = 0;
					num = (nint)notice;
					obj4 = 1;
				}
			}
			bool flag2 = p.hsSecurity < 4;
			NoticeAt noticeAt = (NoticeAt)num;
			if (!flag2)
			{
				Unlock(p, "h_status1", notice);
				object obj5 = 0;
				noticeAt = notice;
			}
			if (obj4 != null)
			{
				Action changed = HStatus.Changed;
				if (HStatus.Changed != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v480.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
				Action changed2 = EroUnlocks.m_Changed;
				if (EroUnlocks.m_Changed != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v432.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
		}

		private static void QueueNotice(PlayerData p, string id, NoticeAt notice)
		{
			if (notice != NoticeAt.Now)
			{
				if (p.eroNoticePending == null)
				{
					List<string> eroNoticePending = new List<string>();
					p.eroNoticePending = eroNoticePending;
				}
				if (!((List<object>)(object)p.eroNoticePending).Contains((object)id))
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1800025F0");
				}
			}
			else
			{
				ShowNotice(id);
			}
		}

		public static bool MeasureSnapshot(out int month, out int day, out float boobs, out float nipples)
		{
			//IL_010b: Expected I4, but got Obj
			//IL_0118: Expected I4, but got Obj
			//IL_013c: Expected I4, but got Obj
			PlayerData player = Player;
			if (player != null)
			{
				month.m_value = player.measureUpperMonth;
				day.m_value = player.measureUpperDate;
				boobs.m_value = player.measureUpperBoobs;
				nipples.m_value = player.measureUpperNipples;
				int num = player.measureUpperMonth ^ player.measureUpperMonth;
				int num2 = player.measureUpperMonth & num;
				bool flag = num2 < 0;
				bool flag2 = player.measureUpperMonth < 0;
				bool flag3 = player.measureUpperMonth == 0;
				bool flag4 = flag2 == flag;
				bool flag5 = !flag3;
				return flag5 & flag4;
			}
			month.m_value = (int)player;
			day.m_value = (int)player;
			boobs.m_value = 0f;
			nipples.m_value = 0f;
			return (byte)(int)player != 0;
		}

		public static void ShowNotice(string id)
		{
			//IL_00d2: Expected I4, but got Obj
			//IL_00c4: Expected Obj, but got I4
			float unscaledTime = Time.unscaledTime;
			float num = unscaledTime - _lastNoticeTime;
			Font font = ((5.5f > num) ? ((Font)(_stack + 1)) : null);
			_stack = (int)font;
			_lastNoticeTime = unscaledTime;
			bool flag = DataManager.instance != null;
			bool flag2 = !flag;
			Font font2 = null;
			if (!flag2)
			{
				Font currentFont = DataManager.instance.GetCurrentFont();
				font2 = currentFont;
			}
			string key = "ero.notice." + id;
			string message = UIText.Get(key);
			Vector2 offset = default;
			LobbyToast lobbyToast = LobbyToast.Show(message, font2, offset);
		}

		private static void ProcessLobbyNotices()
		{
			PlayerData player = Player;
			if (player == null)
			{
				return;
			}
			if (player.fertilityNoticePending)
			{
				player.fertilityNoticePending = false;
				ShowNotice("fertility");
			}
			if (player.eroNoticePending != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				string id = default;
				while (enumerator.MoveNext())
				{
					ShowNotice(id);
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
				List<string> eroNoticePending = player.eroNoticePending;
				int version = eroNoticePending._version + 1;
				eroNoticePending._version = version;
				eroNoticePending._size = 0;
				if (eroNoticePending._size > 0)
				{
					Array.Clear(eroNoticePending._items, 0, eroNoticePending._size);
				}
			}
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Hook()
		{
			UnityAction<Scene, LoadSceneMode> value = (UnityAction<Scene, LoadSceneMode>)(object)new UnityAction<Scene, System.Int32Enum>(OnSceneLoaded);
			SceneManager.sceneLoaded -= value;
			UnityAction<Scene, LoadSceneMode> value2 = (UnityAction<Scene, LoadSceneMode>)(object)new UnityAction<Scene, System.Int32Enum>(OnSceneLoaded);
			SceneManager.sceneLoaded += value2;
			Scene activeScene = SceneManager.GetActiveScene();
			OnSceneLoaded(activeScene, LoadSceneMode.Single);
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			if (!(DataManager.instance != null))
			{
				return;
			}
			Scene scene2 = default;
			string name = scene2.name;
			if (name != "Lobby")
			{
				MassageStateManager massageStateManager = UnityEngine.Object.FindFirstObjectByType<MassageStateManager>();
				if (massageStateManager != null)
				{
					GameObject gameObject = new GameObject("[EroUnlocks watcher]");
					SceneManager.MoveGameObjectToScene(gameObject, scene2);
					MassageWatcher massageWatcher = gameObject.AddComponent<MassageWatcher>();
				}
			}
			else
			{
				_003CLobbyArrived_003Ed__34 obj = new _003CLobbyArrived_003Ed__34(0);
				obj._003C_003E1__state = 0;
				Coroutine coroutine = DataManager.instance.StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003CLobbyArrived_003Ed__34))]
		private static IEnumerator LobbyArrived()
		{
			_003CLobbyArrived_003Ed__34 obj = new _003CLobbyArrived_003Ed__34(0);
			obj._003C_003E1__state = 0;
			return obj;
		}
	}
}

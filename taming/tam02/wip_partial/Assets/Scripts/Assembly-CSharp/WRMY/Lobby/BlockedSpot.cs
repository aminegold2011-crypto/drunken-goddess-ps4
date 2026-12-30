using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;

namespace WRMY.Lobby
{
	public class BlockedSpot : MonoBehaviour, IPointerClickHandler, IEventSystemHandler
	{
		[CompilerGenerated]
		private sealed class _003CClickRoutine_003Ed__10 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public BlockedSpot _003C_003E4__this;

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
			public _003CClickRoutine_003Ed__10(int _003C_003E1__state)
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
				//IL_019e: Expected I4, but got I8
				//IL_03d6: Expected I4, but got Obj
				//IL_0050: Expected Obj, but got I
				//IL_01d4: Expected Obj, but got I
				//IL_00ee: Expected Obj, but got I
				//IL_007e: Expected Obj, but got I
				//IL_0141: Expected Obj, but got I
				//IL_00d2: Expected Obj, but got I
				//IL_00d2: Expected Obj, but got I
				//IL_02d6: Expected Obj, but got I
				//IL_0264: Expected Obj, but got I4
				//IL_0271: Unknown result type (might be due to invalid IL or missing references)
				//IL_0276: Expected Obj, but got Unknown
				//IL_027f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0284: Expected Obj, but got Unknown
				//IL_0291: Unknown result type (might be due to invalid IL or missing references)
				//IL_0296: Expected I4, but got Unknown
				//IL_0390: Expected Obj, but got I
				//IL_037b: Expected Obj, but got I
				//IL_03aa: Expected Obj, but got I
				object obj = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						_ = 1;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+28]");
						if ((UnityEngine.Object)0 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+38]");
							if (!string.IsNullOrEmpty((string)0))
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+28]");
								if ((nint)0 == 0)
								{
									goto IL_03c8;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+28]");
								nint num = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+38]");
								((PlayerManager)num).ShowPlayer((string)0);
							}
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+28]");
						if (!((UnityEngine.Object)0 != null))
						{
							goto IL_01c2;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+28]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+28]");
							IEnumerator enumerator = ((PlayerManager)0).WaitUntilArrived();
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_03af;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_01c2;
					}
				}
				goto IL_03c8;
				IL_0438:
				int num2;
				if (num2 != seenDate)
				{
					if (seenToday == null)
					{
						goto IL_03c8;
					}
					seenToday.Clear();
					seenDate = num2;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+20]");
				bool flag = (nint)0 == 0;
				string item = "";
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+20]");
					item = (string)0;
				}
				if (seenToday != null)
				{
					bool flag2 = seenToday.Add(item);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+30]");
					if ((nint)0 != 0)
					{
						_ = 0;
						Action action = () =>
						{
							_003C_003E4__this.busy = false;
						};
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+30]");
						if ((nint)0 != 0)
						{
							string fileName;
							if (!flag2)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+48]");
								fileName = (string)0;
							}
							else
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+40]");
								fileName = (string)0;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+30]");
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+30]");
								((DialogueManager)0).ShowDialogue(fileName);
								goto IL_03af;
							}
						}
					}
				}
				goto IL_03c8;
				IL_03c8:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01c2:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (System.Object)+30]");
				if ((UnityEngine.Object)0 != null)
				{
					if (DataManager.instance != null)
					{
						DataManager instance = DataManager.instance;
						if ((object)DataManager.instance == null)
						{
							goto IL_03c8;
						}
						PlayerData nowPlayer = instance.nowPlayer;
						if (instance.nowPlayer != null)
						{
							object obj2 = nowPlayer.currentYear * 100;
							object obj3 = obj2 + nowPlayer.currentMonth;
							object obj4 = obj3 * 100;
							num2 = obj4 + nowPlayer.currentDay;
							goto IL_0438;
						}
					}
					num2 = 0;
					goto IL_0438;
				}
				_ = 0;
				goto IL_03af;
				IL_03af:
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

		[Tooltip("Unique name of this place, used to remember the first click of the day")]
		public string id;

		public PlayerManager playerManager;

		public DialogueManager dialogueManager;

		[Tooltip("PlayerManager key of the spot in front of this place")]
		public string spotKey;

		[Tooltip("Resources/Dialogue/... shown on the first click of the day")]
		public string firstDialogue;

		[Tooltip("Resources/Dialogue/... shown on later clicks the same day")]
		public string againDialogue;

		private static readonly HashSet<string> seenToday;

		private static int seenDate;

		private bool busy;

		public void OnPointerClick(PointerEventData eventData)
		{
			if (eventData.button != PointerEventData.InputButton.Left || busy)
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
			_003CClickRoutine_003Ed__10 obj = new _003CClickRoutine_003Ed__10(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CClickRoutine_003Ed__10))]
		private IEnumerator ClickRoutine()
		{
			_003CClickRoutine_003Ed__10 obj = new _003CClickRoutine_003Ed__10(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private static bool MarkSeen(string key)
		{
			//IL_010d: Expected I4, but got Obj
			//IL_0079: Expected Obj, but got I4
			//IL_0086: Unknown result type (might be due to invalid IL or missing references)
			//IL_008b: Expected Obj, but got Unknown
			//IL_0094: Unknown result type (might be due to invalid IL or missing references)
			//IL_0099: Expected Obj, but got Unknown
			//IL_00a6: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ab: Expected I4, but got Unknown
			int num;
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance == null)
				{
					goto IL_00ff;
				}
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					object obj = nowPlayer.currentYear * 100;
					object obj2 = obj + nowPlayer.currentMonth;
					object obj3 = obj2 * 100;
					num = obj3 + nowPlayer.currentDay;
					goto IL_013e;
				}
			}
			num = 0;
			goto IL_013e;
			IL_00ff:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_013e:
			if (num != seenDate)
			{
				if (seenToday == null)
				{
					goto IL_00ff;
				}
				seenToday.Clear();
				seenDate = num;
			}
			bool flag = key == null;
			string item = "";
			if (!flag)
			{
				item = key;
			}
			if (seenToday != null)
			{
				return seenToday.Add(item);
			}
			goto IL_00ff;
		}

		private static int Today()
		{
			//IL_00bf: Expected I4, but got Obj
			//IL_0074: Expected Obj, but got I4
			//IL_0081: Unknown result type (might be due to invalid IL or missing references)
			//IL_0086: Expected Obj, but got Unknown
			//IL_008f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0094: Expected Obj, but got Unknown
			//IL_00a1: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a6: Expected I4, but got Unknown
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (int)ex;
				}
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					object obj = nowPlayer.currentYear * 100;
					object obj2 = obj + nowPlayer.currentMonth;
					object obj3 = obj2 * 100;
					return obj3 + nowPlayer.currentDay;
				}
			}
			return 0;
		}

		public BlockedSpot()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6E00]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			againDialogue = "Map/not_yet";
		}

		static BlockedSpot()
		{
			//IL_0013: Expected I4, but got I8
			HashSet<string> hashSet = (HashSet<string>)(object)new HashSet<object>();
			seenToday = hashSet;
			seenDate = -1;
		}
	}
}

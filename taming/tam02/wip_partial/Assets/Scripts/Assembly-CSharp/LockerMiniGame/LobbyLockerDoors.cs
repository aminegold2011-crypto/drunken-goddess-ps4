using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public class LobbyLockerDoors : MonoBehaviour
	{
		[Serializable]
		public class Door
		{
			public string id;

			public Image image;

			public Button button;

			public bool wood;

			public Sprite closedSprite;

			public Sprite openSprite;
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass19_0
		{
			public string id;

			internal bool _003CIsInUse_003Eb__0(Door d)
			{
				//IL_003c: Expected Obj, but got I
				//IL_0025: Expected I4, but got Obj
				if (d == null)
				{
					return (byte)(int)d != 0;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [d @ rdx (LockerMiniGame.LobbyLockerDoors+Door)+10]");
				return (string)0 == id;
			}
		}

		[CompilerGenerated]
		private sealed class _003CClickRoutine_003Ed__24 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LobbyLockerDoors _003C_003E4__this;

			public int i;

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
			public _003CClickRoutine_003Ed__24(int _003C_003E1__state)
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
				//IL_00ec: Expected I4, but got I8
				//IL_03e1: Expected I4, but got Obj
				LobbyLockerDoors lobbyLockerDoors = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					bool[] busy = lobbyLockerDoors._busy;
					if (i >= busy.Length)
					{
						goto IL_03d3;
					}
					_ = 1;
					PlayerManager playerManager = UnityEngine.Object.FindAnyObjectByType<PlayerManager>();
					if (playerManager != null)
					{
						IEnumerator enumerator = playerManager.WaitUntilArrived();
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_03e1;
					}
					_003C_003E1__state = -1;
				}
				Door door = lobbyLockerDoors.doors[i];
				if (!lobbyLockerDoors.InUseNow(i))
				{
					bool[] open = lobbyLockerDoors._open;
					int num = i;
					if (i >= open.Length)
					{
						goto IL_03d3;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v376 @ rax_v20 (System.Int32)+20+v100 @ rdx_v14 (System.Boolean[])]");
					bool flag = (nint)0 == 0;
					int num2 = i;
					if (door.image != null)
					{
						bool[] open2 = lobbyLockerDoors._open;
						int num3 = i;
						if (i >= open2.Length)
						{
							goto IL_03d3;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v121 @ rax_v27 (System.Int32)+20+v127 @ rcx_v21 (System.Boolean[])]");
						Sprite sprite = (((nint)0 == 0) ? door.closedSprite : door.openSprite);
						door.image.sprite = sprite;
					}
					if (door.wood)
					{
						lobbyLockerDoors.PlaySe(lobbyLockerDoors.woodOpenSe);
					}
					else
					{
						lobbyLockerDoors.PlaySe(lobbyLockerDoors.metalOpenSe);
					}
				}
				else
				{
					int index = ((!door.wood) ? lobbyLockerDoors.metalLockedSe : lobbyLockerDoors.woodLockedSe);
					lobbyLockerDoors.PlaySe(index);
					if (lobbyLockerDoors.dialogueManager != null && !string.IsNullOrEmpty(lobbyLockerDoors.lockedDialogue))
					{
						lobbyLockerDoors.dialogueManager.ShowDialogue(lobbyLockerDoors.lockedDialogue);
					}
				}
				bool[] busy2 = lobbyLockerDoors._busy;
				if (i >= busy2.Length)
				{
					goto IL_03d3;
				}
				_ = 0;
				goto IL_03e1;
				IL_03e1:
				return false;
				IL_03d3:
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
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

		public List<Door> doors;

		public SoundManager soundManager;

		[Tooltip("Lobby dialogue window for the 'locked' monologue. Empty = sound only")]
		public DialogueManager dialogueManager;

		[Tooltip("Resources/Dialogue/... file shown when a locker is in use")]
		public string lockedDialogue;

		[Header("Women's locker room")]
		[Tooltip("Id prefix of the women's locker room lockers")]
		public string womenPrefix;

		[Tooltip("Arin's locker (always in use)")]
		public string arinLockerId;

		[Header("Men's locker room after the massage")]
		[Tooltip("Locker a customer stands at after the massage (shopState 1, ML_LateGuests): the player does not walk there, only a monologue")]
		public string lateGuestLockerId;

		public string lateGuestDialogue;

		[Tooltip("Chance (0-1) that a locker is in use on a given day")]
		[Range(0f, 1f)]
		public float inUseChance;

		[Header("SoundManager.seClips indexes")]
		public int metalLockedSe;

		public int metalOpenSe;

		public int woodLockedSe;

		public int woodOpenSe;

		private bool[] _inUse;

		private bool[] _open;

		private bool[] _busy;

		private void Start()
		{
			//IL_0085: Expected I4, but got I8
			//IL_035f: Expected Obj, but got I4
			//IL_00b8: Expected Obj, but got I4
			//IL_00c1: Unknown result type (might be due to invalid IL or missing references)
			//IL_00c6: Expected Obj, but got Unknown
			//IL_00cf: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d4: Expected I4, but got Unknown
			int num;
			bool aloneDay;
			int num3;
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					num = nowPlayer.daysSinceArinArrived;
					int num2 = (int)(nowPlayer.currentDay & 0x80000003L);
					if ((nint)instance.nowPlayer < 0)
					{
						object obj = num2 - 1;
						object obj2 = obj | -4;
						num2 = obj2 + 1;
					}
					object obj3 = num2 - 1;
					bool flag = obj3 == null;
					aloneDay = flag;
					num3 = num;
					goto IL_0388;
				}
			}
			aloneDay = false;
			num3 = 0;
			num = 0;
			goto IL_0388;
			IL_0388:
			List<Door> list = doors;
			bool[] inUse = new bool[list._size];
			_inUse = inUse;
			bool[] open = new bool[list._size];
			_open = open;
			bool[] busy = new bool[list._size];
			_busy = busy;
			bool flag2 = list._size <= 0;
			int num4 = 0;
			if (flag2)
			{
				return;
			}
			while (true)
			{
				Door door = doors[num4];
				if (door != null)
				{
					bool[] inUse2 = _inUse;
					bool flag3 = IsInUseToday(door, num, aloneDay);
					if (door.image != null && door.closedSprite != null)
					{
						door.image.sprite = door.closedSprite;
					}
					if (door.button != null)
					{
						int index = num4;
						Button button = door.button;
						UnityAction call = () =>
						{
							LobbyLockerDoors lobbyLockerDoors = this;
							int i = index;
							bool[] busy2 = lobbyLockerDoors._busy;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v8 @ rsi_v1 (System.Int32)+20+v50 @ rcx_v4 (System.Boolean[])]");
							if ((nint)0 == 0)
							{
								if (!lobbyLockerDoors.GuestAtLocker(i))
								{
									Coroutine coroutine = lobbyLockerDoors.StartCoroutine(new _003CClickRoutine_003Ed__24(0)
									{
										_003C_003E1__state = 0,
										_003C_003E4__this = lobbyLockerDoors,
										i = i
									});
								}
								else if (lobbyLockerDoors.dialogueManager != null)
								{
									DialogueManager dialogueManager = lobbyLockerDoors.dialogueManager;
									if (!dialogueManager.isDialogue && !string.IsNullOrEmpty(lobbyLockerDoors.lateGuestDialogue))
									{
										DialogueManager dialogueManager2 = lobbyLockerDoors.dialogueManager;
										dialogueManager2.OnDialogueLineStart = null;
										lobbyLockerDoors.dialogueManager.ShowDialogue(lobbyLockerDoors.lateGuestDialogue);
									}
								}
							}
						};
						button.onClick.AddListener(call);
					}
				}
				num4++;
				if (num4 < list._size)
				{
					num = num3;
					continue;
				}
				break;
			}
		}

		private bool IsInUseToday(Door d, int day, bool aloneDay)
		{
			//IL_01d7: Expected Obj, but got I4
			//IL_01f1: Expected Obj, but got I4
			//IL_0255: Expected Obj, but got I8
			//IL_0271: Expected I4, but got Obj
			//IL_010c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0111: Expected I4, but got Unknown
			//IL_011f: Expected Obj, but got I4
			if (d.openSprite != null && d.id != arinLockerId)
			{
				bool flag = !string.IsNullOrEmpty(womenPrefix) && d.id != null && d.id.StartsWith(womenPrefix, StringComparison.Ordinal);
				object obj = flag & aloneDay;
				bool flag2 = obj == null;
				object obj2 = !flag2;
				if (obj2 == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C75]");
					if ((nint)0 == 0)
					{
						_ = 1;
					}
					int num = default;
					string text = num.ToString();
					string text2 = d.id + "#" + text;
					bool flag3 = text2 == null;
					int num2 = 0;
					bool flag4 = false;
					object obj3 = 2166136261L;
					if (flag3)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					while ((flag4 ? 1 : 0) < text2.Length)
					{
						char c = text2[num2];
						int num3 = c ^ obj3;
						obj3 = num3 * 16777619;
						num2++;
						flag4 = (byte)num2 != 0;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsi2sd xmm0,rax\"");
					float num4 = 0f * 5.9604645E-08f;
					bool flag5 = inUseChance < num4;
					float num5 = inUseChance - num4;
					bool flag6 = num5 == 0f;
					bool flag7 = !flag5;
					bool flag8 = !flag6;
					return flag8 & flag7;
				}
				return false;
			}
			return true;
		}

		public bool IsInUse(string id)
		{
			//IL_00ac: Expected I4, but got Obj
			_003C_003Ec__DisplayClass19_0 CS_0024_003C_003E8__locals3 = new _003C_003Ec__DisplayClass19_0();
			if (CS_0024_003C_003E8__locals3 != null)
			{
				CS_0024_003C_003E8__locals3.id = id;
				Predicate<Door> match = (Predicate<object>)((Door d) =>
				{
					//IL_003c: Expected Obj, but got I
					//IL_0025: Expected I4, but got Obj
					if (d == null)
					{
						return (byte)(int)d != 0;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [d @ rdx (LockerMiniGame.LobbyLockerDoors+Door)+10]");
					return (string)0 == CS_0024_003C_003E8__locals3.id;
				});
				if (doors != null)
				{
					int num = doors.FindIndex(match);
					if (num < 0)
					{
						return false;
					}
					return InUseNow(num);
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private bool InUseNow(int i)
		{
			//IL_01c9: Expected I4, but got Obj
			//IL_0171: Expected Obj, but got I4
			if (_inUse != null)
			{
				bool[] inUse = _inUse;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [i @ rdx (System.Int32)+20+v44 @ rcx_v3 (System.Boolean[])]");
				if ((nint)0 != 0)
				{
					if (doors != null)
					{
						Door door = doors[i];
						if (door == null)
						{
							goto IL_0190;
						}
						if (doors != null)
						{
							Door door2 = doors[i];
							if (door2 != null)
							{
								if (door2.openSprite != null && DataManager.instance != null)
								{
									DataManager instance = DataManager.instance;
									if ((object)DataManager.instance == null)
									{
										goto IL_01bb;
									}
									PlayerData nowPlayer = instance.nowPlayer;
									if (instance.nowPlayer != null)
									{
										object obj = nowPlayer._shopState - 2;
										bool flag = obj == null;
										return !flag;
									}
								}
								goto IL_0190;
							}
						}
					}
					goto IL_01bb;
				}
			}
			return false;
			IL_01bb:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0190:
			return true;
		}

		private void OnClicked(int i)
		{
			bool[] busy = _busy;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [i @ rdx (System.Int32)+20+v30 @ rcx_v2 (System.Boolean[])]");
			if ((nint)0 != 0)
			{
				return;
			}
			if (!GuestAtLocker(i))
			{
				_003CClickRoutine_003Ed__24 obj = new _003CClickRoutine_003Ed__24(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.i = i;
				Coroutine coroutine = StartCoroutine(obj);
			}
			else if (this.dialogueManager != null)
			{
				DialogueManager dialogueManager = this.dialogueManager;
				if (!dialogueManager.isDialogue && !string.IsNullOrEmpty(lateGuestDialogue))
				{
					DialogueManager dialogueManager2 = this.dialogueManager;
					dialogueManager2.OnDialogueLineStart = null;
					this.dialogueManager.ShowDialogue(lateGuestDialogue);
				}
			}
		}

		private bool GuestAtLocker(int i)
		{
			//IL_0155: Expected I4, but got Obj
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer == null || nowPlayer._shopState != 1)
					{
						goto IL_0141;
					}
					if (doors != null)
					{
						Door door = doors[i];
						if (door == null)
						{
							goto IL_0141;
						}
						if (doors != null)
						{
							Door door2 = doors[i];
							if (door2 != null)
							{
								return door2.id == lateGuestLockerId;
							}
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			goto IL_0141;
			IL_0141:
			return false;
		}

		private void LateUpdate()
		{
			//IL_00cb: Expected Obj, but got I4
			//IL_00d8: Expected I4, but got Obj
			//IL_013b: Expected I4, but got Obj
			//IL_0144: Unknown result type (might be due to invalid IL or missing references)
			//IL_0149: Expected Obj, but got Unknown
			if (_inUse == null)
			{
				return;
			}
			List<Door> list = doors;
			int num = 0;
			for (int num2 = 0; num2 < list._size; num2 = num)
			{
				Door door = doors[num];
				if (door != null)
				{
					Button button = door.button;
					if (door.button != null && door.id == lateGuestLockerId)
					{
						bool flag = GuestAtLocker(num);
						object obj = (flag ? 1 : 0) ^ 1;
						UnityEventCallState state = (UnityEventCallState)(obj + obj);
						button = null;
						while (true)
						{
							Button button2 = door.button;
							int persistentEventCount = button2.onClick.GetPersistentEventCount();
							if ((nint)button >= persistentEventCount)
							{
								break;
							}
							Button button3 = door.button;
							button3.onClick.SetPersistentListenerState((int)button, state);
							button = (Button)(button + 1);
						}
					}
				}
				list = doors;
				num++;
			}
		}

		[IteratorStateMachine(typeof(_003CClickRoutine_003Ed__24))]
		private IEnumerator ClickRoutine(int i)
		{
			_003CClickRoutine_003Ed__24 obj = new _003CClickRoutine_003Ed__24(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.i = i;
			return obj;
		}

		private void PlaySe(int index)
		{
			if (soundManager != null)
			{
				soundManager.PlaySE(index);
			}
		}

		private static float Roll(int day, string id)
		{
			//IL_00ee: Expected Obj, but got I8
			//IL_0070: Unknown result type (might be due to invalid IL or missing references)
			//IL_0075: Expected I4, but got Unknown
			//IL_0083: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C75]");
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

		public LobbyLockerDoors()
		{
			List<Door> list = new List<Door>();
			doors = list;
			lockedDialogue = "Locker/locker_in_use";
			womenPrefix = "WL";
			arinLockerId = "WL345_4";
			lateGuestLockerId = "ML345_4";
			lateGuestDialogue = "Locker/late_guest_locker";
			inUseChance = 0.4f;
			metalLockedSe = 2;
			metalOpenSe = 3;
			woodLockedSe = 4;
			woodOpenSe = 5;
		}
	}
}

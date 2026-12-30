using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace LockerMiniGame
{
	[RequireComponent(typeof(Button))]
	public class LockerEntryDoor : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CEnterRoutine_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerEntryDoor _003C_003E4__this;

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
			public _003CEnterRoutine_003Ed__14(int _003C_003E1__state)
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
				//IL_00f6: Expected I4, but got I8
				//IL_0412: Expected I4, but got Obj
				//IL_0171: Expected Obj, but got I
				//IL_045d: Expected Obj, but got I8
				//IL_0302: Unknown result type (might be due to invalid IL or missing references)
				//IL_0307: Expected Obj, but got Unknown
				//IL_0310: Unknown result type (might be due to invalid IL or missing references)
				//IL_0315: Expected Obj, but got Unknown
				//IL_031e: Unknown result type (might be due to invalid IL or missing references)
				//IL_0323: Expected Obj, but got Unknown
				LockerEntryDoor lockerEntryDoor = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						lockerEntryDoor._busy = true;
						PlayerManager playerManager = UnityEngine.Object.FindAnyObjectByType<PlayerManager>();
						if (!(playerManager != null))
						{
							goto IL_04a7;
						}
						if ((object)playerManager != null)
						{
							IEnumerator enumerator = playerManager.WaitUntilArrived();
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							return true;
						}
					}
					goto IL_0404;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_03df;
				}
				_003C_003E1__state = -1;
				goto IL_04a7;
				IL_049d:
				Action after = null;
				goto IL_0485;
				IL_03df:
				return false;
				IL_0404:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0485:
				string file;
				_003C_003E4__this.Talk(file, after);
				goto IL_03df;
				IL_04a7:
				UnityEngine.Object instance = DataManager.instance;
				if ((object)_003C_003E4__this != null)
				{
					if (!(lockerEntryDoor.dialogueManager != null) || !(DataManager.instance != null))
					{
						lockerEntryDoor._busy = false;
						_003C_003E4__this.OpenLocker();
						return false;
					}
					if ((object)DataManager.instance != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rdi_v2 (UnityEngine.Object)+28]");
						object obj = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v107 @ rdi_v2 (UnityEngine.Object)+28]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+150]");
							if ((nint)0 >= (nint)0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+150]");
								nint num = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+24]");
								if (num < 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+54]");
									if ((nint)0 != 1)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+158]");
										nint num2 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+24]");
										if (num2 != 0)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+54]");
											if ((nint)0 == 0)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+110]");
												if ((nint)0 == 0)
												{
													if (ArinLobbyFlow.IsCalledToday)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+154]");
														file = (((nint)0 != 0) ? lockerEntryDoor.dialogueStart : lockerEntryDoor.dialogueStartFirst);
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+20]");
														object obj2 = 0 & 0x80000003L;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+154]");
														if ((nint)0 < (nint)0)
														{
															object obj3 = obj2 - 1;
															object obj4 = obj3 | -4;
															obj2 = obj4 + 1;
														}
														if ((nint)obj2 != 1)
														{
															Action action = _003C_003E4__this.OpenLocker;
															after = action;
														}
														else
														{
															Action action2 = () =>
															{
																_003C_003E4__this._busy = true;
																Action after2 = _003C_003E4__this.OpenLocker;
																_003C_003E4__this.Talk(_003C_003E4__this.dialogueAloneToday, after2);
															};
															after = action2;
														}
														goto IL_0485;
													}
													file = lockerEntryDoor.dialogueLobbyWait;
													goto IL_049d;
												}
											}
										}
										file = lockerEntryDoor.dialogueDoneToday;
									}
									else
									{
										file = lockerEntryDoor.dialogueLateGuests;
									}
								}
								else
								{
									file = lockerEntryDoor.dialogueSameDay;
								}
							}
							else
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v108 @ rdi_v4+24]");
								_ = 0;
								file = lockerEntryDoor.dialogueFound;
							}
							goto IL_049d;
						}
					}
				}
				goto IL_0404;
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

		[Tooltip("Locker cut-scene to open. Empty = load the minigame directly")]
		public LockerCutscene cutscene;

		[Tooltip("The lobby's dialogue window. Empty = skip the monologues")]
		public DialogueManager dialogueManager;

		[Header("Dialogue files (Resources/Dialogue/...)")]
		public string dialogueFound;

		public string dialogueSameDay;

		public string dialogueDoneToday;

		[Tooltip("Arin has not been told to get ready for the massage yet")]
		public string dialogueLobbyWait;

		public string dialogueStartFirst;

		public string dialogueStart;

		[Tooltip("Extra line before the cut-scene on days when Arin is the only woman in the changing room")]
		public string dialogueAloneToday;

		[Tooltip("After the massage (shopState 1): other customers are in the men's room, no minigame now")]
		public string dialogueLateGuests;

		[Tooltip("Scene name of the locker minigame, used only when no cut-scene is assigned")]
		public string lockerScene;

		private bool _busy;

		private void Awake()
		{
			Button component = GetComponent<Button>();
			UnityAction call = Enter;
			component.onClick.AddListener(call);
		}

		public void Enter()
		{
			if (_busy)
			{
				return;
			}
			if (cutscene != null)
			{
				LockerCutscene lockerCutscene = cutscene;
				if (lockerCutscene._state > LockerCutscene.State.Hidden)
				{
					return;
				}
			}
			_003CEnterRoutine_003Ed__14 obj = new _003CEnterRoutine_003Ed__14(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CEnterRoutine_003Ed__14))]
		private IEnumerator EnterRoutine()
		{
			_003CEnterRoutine_003Ed__14 obj = new _003CEnterRoutine_003Ed__14(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private void Talk(string file, Action after)
		{
			DialogueManager dialogueManager = this.dialogueManager;
			dialogueManager.OnDialogueLineStart = null;
			DialogueManager dialogueManager2 = this.dialogueManager;
			Action onDialogueEnd = () =>
			{
				LockerEntryDoor lockerEntryDoor = this;
				lockerEntryDoor._busy = false;
				Action action = after;
				if (after != null)
				{
					IntPtr invoke_impl = ((Delegate)action).invoke_impl;
					IntPtr method = ((Delegate)action).method;
					IntPtr method_code = ((Delegate)action).method_code;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v31 @ rax_v3 (System.IntPtr) (should have been resolved before IL gen)");
				}
			};
			dialogueManager2.OnDialogueEnd = onDialogueEnd;
			this.dialogueManager.ShowDialogue(file);
		}

		private void OpenLocker()
		{
			if (!(cutscene != null))
			{
				if (FadeInOut.Instance == null)
				{
					SceneManager.LoadScene(lockerScene);
				}
				else
				{
					FadeInOut.Instance.FadeOutAndLoadScene(lockerScene);
				}
				return;
			}
			Component component = cutscene;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v75 @ rdi_v3 (UnityEngine.Component)+D8]");
			if ((nint)0 == 0)
			{
				GameObject gameObject = component.gameObject;
				gameObject.SetActive(value: true);
				((MonoBehaviour)component).StopAllCoroutines();
				LockerCutscene._003COpenRoutine_003Ed__36 obj = new LockerCutscene._003COpenRoutine_003Ed__36(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = (LockerCutscene)component;
				Coroutine coroutine = ((MonoBehaviour)component).StartCoroutine((IEnumerator)obj);
			}
		}

		public LockerEntryDoor()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C90]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			dialogueFound = "Locker/found";
			dialogueSameDay = "Locker/same_day";
			dialogueDoneToday = "Locker/done_today";
			dialogueLobbyWait = "Locker/lobby_wait";
			dialogueStartFirst = "Locker/start_first";
			dialogueStart = "Locker/start";
			dialogueAloneToday = "Locker/alone_today";
			dialogueLateGuests = "Locker/late_guests";
			lockerScene = "LockerMiniGame";
		}
	}
}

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
using WRMY.Lobby;

namespace LockerMiniGame
{
	[DefaultExecutionOrder(1000)]
	public class ArinLobbyFlow : MonoBehaviour
	{
		public enum AfterMassageSpot
		{
			ChangingRoom = 0,
			Hall = 1,
			Shower = 2,
			Toilet = 3
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass53_0
		{
			public ArinLobbyFlow _003C_003E4__this;

			public GameObject manager;

			internal void _003CReturnAfterFRoutine_003Eb__0()
			{
				ArinLobbyFlow arinLobbyFlow = _003C_003E4__this;
				if (arinLobbyFlow.dialogueTrigger != null)
				{
					ArinLobbyFlow arinLobbyFlow2 = _003C_003E4__this;
					if (arinLobbyFlow2.standing != null)
					{
						ArinLobbyFlow arinLobbyFlow3 = _003C_003E4__this;
						if (arinLobbyFlow3.standing.activeSelf)
						{
							ArinLobbyFlow arinLobbyFlow4 = _003C_003E4__this;
							arinLobbyFlow4.dialogueTrigger.FadeCharacter(arinLobbyFlow4.standing, fadeIn: false);
						}
					}
					if (manager != null && manager.activeSelf)
					{
						ArinLobbyFlow arinLobbyFlow5 = _003C_003E4__this;
						arinLobbyFlow5.dialogueTrigger.FadeCharacter(manager, fadeIn: false);
					}
				}
				ArinLobbyFlow arinLobbyFlow6 = _003C_003E4__this;
				arinLobbyFlow6._busy = false;
				ArinLobbyFlow arinLobbyFlow7 = _003C_003E4__this;
				arinLobbyFlow7._returnTalkPending = false;
				if (DataManager.instance != null)
				{
					DataManager.instance.AutoSave();
				}
			}
		}

		[CompilerGenerated]
		private sealed class _003CAloneDayNoticeRoutine_003Ed__54 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ArinLobbyFlow _003C_003E4__this;

			private PlayerData _003Cp_003E5__2;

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
			public _003CAloneDayNoticeRoutine_003Ed__54(int _003C_003E1__state)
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
				//IL_02ba: Expected I4, but got I8
				//IL_0319: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_0066: Expected I4, but got I8
				//IL_0052: Expected I4, but got I8
				ArinLobbyFlow arinLobbyFlow = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_029d;
						}
						_003C_003E1__state = -1;
					}
					else
					{
						_003C_003E1__state = -1;
						PlayerData player = Player;
						_003Cp_003E5__2 = player;
					}
					if (_003Cp_003E5__2 != null)
					{
						PlayerData playerData = _003Cp_003E5__2;
						if (playerData.opening)
						{
							if ((object)_003C_003E4__this == null)
							{
								goto IL_030b;
							}
							if (!arinLobbyFlow._returnTalkPending)
							{
								if (arinLobbyFlow.dialogueManager != null)
								{
									DialogueManager dialogueManager = arinLobbyFlow.dialogueManager;
									if ((object)arinLobbyFlow.dialogueManager == null)
									{
										goto IL_030b;
									}
									if (dialogueManager.isDialogue)
									{
										goto IL_018f;
									}
								}
								if (_003Cp_003E5__2 != null)
								{
									PlayerData playerData2 = _003Cp_003E5__2;
									if (!playerData2.aloneDayNoticeShown && playerData2._shopState == 0)
									{
										playerData2.aloneDayNoticeShown = true;
										Font font;
										if (!(DataManager.instance != null))
										{
											font = null;
										}
										else
										{
											if ((object)DataManager.instance == null)
											{
												goto IL_030b;
											}
											Font currentFont = DataManager.instance.GetCurrentFont();
											font = currentFont;
										}
										string message = UIText.Get("ui.notice.alone_day");
										if ((object)_003C_003E4__this == null)
										{
											goto IL_030b;
										}
										Vector2 offset = default;
										LobbyToast lobbyToast = LobbyToast.Show(message, font, offset);
									}
								}
								goto IL_029d;
							}
						}
						goto IL_018f;
					}
					goto IL_029d;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this == null)
				{
					goto IL_030b;
				}
				WaitForSeconds waitForSeconds = new WaitForSeconds(arinLobbyFlow.aloneNoticeDelay);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				goto IL_0397;
				IL_029d:
				return false;
				IL_0397:
				return true;
				IL_018f:
				_003C_003E2__current = null;
				_003C_003E1__state = 2;
				goto IL_0397;
				IL_030b:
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

		[CompilerGenerated]
		private sealed class _003CFadeOutLobbySD_003Ed__66 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ArinLobbyFlow _003C_003E4__this;

			private CanvasGroup _003Cgroup_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003CFadeOutLobbySD_003Ed__66(int _003C_003E1__state)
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
				//IL_01d5: Expected I4, but got I8
				//IL_038a: Expected I4, but got Obj
				ArinLobbyFlow arinLobbyFlow = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						if (!(arinLobbyFlow.lobbySD != null))
						{
							goto IL_034e;
						}
						if ((object)arinLobbyFlow.lobbySD != null)
						{
							if (!arinLobbyFlow.lobbySD.activeInHierarchy)
							{
								goto IL_034e;
							}
							if ((object)arinLobbyFlow.lobbySD != null)
							{
								CanvasGroup component = arinLobbyFlow.lobbySD.GetComponent<CanvasGroup>();
								_003Cgroup_003E5__2 = component;
								if (_003Cgroup_003E5__2 == null)
								{
									if ((object)arinLobbyFlow.lobbySD == null)
									{
										goto IL_037c;
									}
									CanvasGroup canvasGroup = arinLobbyFlow.lobbySD.AddComponent<CanvasGroup>();
									_003Cgroup_003E5__2 = canvasGroup;
								}
								if ((object)_003Cgroup_003E5__2 != null)
								{
									_003Cgroup_003E5__2.blocksRaycasts = false;
									_003Ct_003E5__3 = 0f;
									goto IL_0218;
								}
							}
						}
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_03b6;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num = deltaTime + _003Ct_003E5__3;
					_003Ct_003E5__3 = num;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0218;
					}
				}
				goto IL_037c;
				IL_0218:
				if (arinLobbyFlow.lobbySDFadeTime > _003Ct_003E5__3)
				{
					if ((object)_003Cgroup_003E5__2 != null)
					{
						float num2 = _003Ct_003E5__3 / arinLobbyFlow.lobbySDFadeTime;
						float alpha = 1f - num2;
						_003Cgroup_003E5__2.alpha = alpha;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)arinLobbyFlow.lobbySD != null)
				{
					arinLobbyFlow.lobbySD.SetActive(value: false);
					if ((object)_003Cgroup_003E5__2 != null)
					{
						_003Cgroup_003E5__2.alpha = 1f;
						if ((object)_003Cgroup_003E5__2 != null)
						{
							_003Cgroup_003E5__2.blocksRaycasts = true;
							_003Cgroup_003E5__2 = null;
							goto IL_034e;
						}
					}
				}
				goto IL_037c;
				IL_037c:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_03b6:
				return false;
				IL_034e:
				_003C_003E4__this.RefreshPlacement();
				_003C_003E4__this.UpdateStartGlow();
				arinLobbyFlow._busy = false;
				goto IL_03b6;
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

		[CompilerGenerated]
		private sealed class _003CLateRoutine_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ArinLobbyFlow _003C_003E4__this;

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
			public _003CLateRoutine_003Ed__55(int _003C_003E1__state)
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
				//IL_031d: Expected I4, but got I8
				//IL_038b: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_0052: Expected I4, but got I8
				ArinLobbyFlow arinLobbyFlow = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag && (nint)obj != 1)
					{
						goto IL_02f7;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						if (arinLobbyFlow.dialogueManager != null)
						{
							DialogueManager dialogueManager = arinLobbyFlow.dialogueManager;
							if ((object)arinLobbyFlow.dialogueManager == null)
							{
								goto IL_037d;
							}
							if (dialogueManager.isDialogue)
							{
								_003C_003E2__current = null;
								_003C_003E1__state = 2;
								return true;
							}
						}
						PlayerData player = Player;
						if (player != null)
						{
							player.arinCalledDay = player.daysSinceArinArrived;
						}
						if (arinLobbyFlow.lobbySD != null)
						{
							if ((object)arinLobbyFlow.lobbySD == null)
							{
								goto IL_037d;
							}
							arinLobbyFlow.lobbySD.SetActive(value: false);
						}
						_003C_003E4__this.RefreshPlacement();
						if (arinLobbyFlow.dialogueManager != null)
						{
							string path = "Dialogue/" + arinLobbyFlow.dialogueLate;
							TextAsset textAsset = Resources.Load<TextAsset>(path);
							if (textAsset != null)
							{
								DialogueManager dialogueManager2 = arinLobbyFlow.dialogueManager;
								if ((object)arinLobbyFlow.dialogueManager != null)
								{
									dialogueManager2.OnDialogueLineStart = null;
									DialogueManager dialogueManager3 = arinLobbyFlow.dialogueManager;
									Action onDialogueEnd = _003C_003E4__this.LoadMassageRoom;
									if ((object)arinLobbyFlow.dialogueManager != null)
									{
										dialogueManager3.OnDialogueEnd = onDialogueEnd;
										if ((object)arinLobbyFlow.dialogueManager != null)
										{
											arinLobbyFlow.dialogueManager.ShowDialogue(arinLobbyFlow.dialogueLate);
											goto IL_02f7;
										}
									}
								}
								goto IL_037d;
							}
						}
						_003C_003E4__this.LoadMassageRoom();
						return false;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						arinLobbyFlow._busy = true;
						WaitForSeconds waitForSeconds = new WaitForSeconds(arinLobbyFlow.lateNoticeDelay);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
				}
				goto IL_037d;
				IL_037d:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_02f7:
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

		[CompilerGenerated]
		private sealed class _003CReturnAfterFRoutine_003Ed__53 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ArinLobbyFlow _003C_003E4__this;

			private _003C_003Ec__DisplayClass53_0 _003C_003E8__1;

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
			public _003CReturnAfterFRoutine_003Ed__53(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_0c4b: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0d03: Expected I, but got Obj
				//IL_0052: Expected I4, but got I8
				//IL_0c9c: Expected I, but got Obj
				//IL_0ca5: Unknown result type (might be due to invalid IL or missing references)
				//IL_0caa: Expected Obj, but got Unknown
				//IL_0274: Expected Obj, but got I4
				//IL_0b30: Expected I, but got Obj
				//IL_02a8: Expected Obj, but got I
				//IL_02de: Expected Obj, but got I
				//IL_0ba1: Expected I, but got Obj
				//IL_0ba7: Expected Obj, but got I
				//IL_0be3: Expected I, but got Obj
				//IL_0be9: Expected Obj, but got I
				//IL_06d7: Expected I, but got Obj
				//IL_0766: Expected Obj, but got I4
				//IL_070f: Expected Obj, but got I
				//IL_096f: Expected Obj, but got I
				//IL_0978: Unknown result type (might be due to invalid IL or missing references)
				//IL_097d: Expected Obj, but got Unknown
				//IL_0985: Unknown result type (might be due to invalid IL or missing references)
				//IL_098a: Expected Obj, but got Unknown
				//IL_0a10: Expected Obj, but got Ref
				//IL_0722: Unknown result type (might be due to invalid IL or missing references)
				//IL_0727: Expected Obj, but got Unknown
				//IL_0798: Expected I, but got Obj
				//IL_0a45: Expected I, but got Obj
				//IL_0a4d: Expected Obj, but got Ref
				//IL_0827: Expected Obj, but got I4
				//IL_0eb6: Expected I, but got Obj
				//IL_07d0: Expected Obj, but got I
				//IL_0a94: Expected I, but got Obj
				//IL_0a9c: Expected Obj, but got Ref
				//IL_0834: Expected I, but got Obj
				//IL_0844: Expected Obj, but got I
				//IL_086a: Expected Obj, but got Ref
				//IL_0878: Expected I, but got Obj
				//IL_09b2: Expected Obj, but got I
				//IL_09c9: Unknown result type (might be due to invalid IL or missing references)
				//IL_09ce: Expected Obj, but got Unknown
				//IL_09d6: Unknown result type (might be due to invalid IL or missing references)
				//IL_09db: Expected Obj, but got Unknown
				//IL_0acc: Expected Obj, but got Ref
				//IL_07e3: Unknown result type (might be due to invalid IL or missing references)
				//IL_07e8: Expected Obj, but got Unknown
				//IL_089e: Expected Obj, but got I
				//IL_08c5: Expected Obj, but got Ref
				//IL_08d3: Expected I, but got Obj
				//IL_090d: Expected Obj, but got Ref
				//IL_091b: Expected I, but got Obj
				ArinLobbyFlow arinLobbyFlow = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				UnityEngine.Object obj;
				Transform transform = default;
				if (!flag)
				{
					obj = (UnityEngine.Object)(_003C_003E1__state - 1);
					if (!flag && (nint)obj != 1)
					{
						goto IL_0d79;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						if (arinLobbyFlow.dialogueManager != null)
						{
							DialogueManager dialogueManager = arinLobbyFlow.dialogueManager;
							bool flag2 = (object)arinLobbyFlow.dialogueManager == null;
							transform = null;
							obj = arinLobbyFlow.dialogueManager;
							if (flag2)
							{
								goto IL_0cfb;
							}
							if (dialogueManager.isDialogue)
							{
								_003C_003E2__current = null;
								_003C_003E1__state = 2;
								goto IL_0ef7;
							}
						}
						PlayerData player = Player;
						if (player == null || !(arinLobbyFlow.dialogueManager != null) || !ReturnAfterFDue)
						{
							arinLobbyFlow._returnTalkPending = false;
							goto IL_0d79;
						}
						arinLobbyFlow._busy = true;
						player.arinReturnAfterFDay = player.daysSinceArinArrived;
						if (!(arinLobbyFlow.look != null))
						{
							goto IL_0594;
						}
						bool flag3 = (object)arinLobbyFlow.look == null;
						transform = null;
						obj = arinLobbyFlow.look;
						if (!flag3)
						{
							arinLobbyFlow.look.ApplyDaily();
							int num = ArinStandingLook.SeasonOutfit();
							obj = arinLobbyFlow.look;
							bool flag4;
							if (num == 1)
							{
								flag4 = false;
							}
							else
							{
								object obj2 = num - 4;
								bool flag5 = obj2 == null;
								flag4 = !flag5;
							}
							bool flag6 = (object)obj == null;
							transform = null;
							if (!flag6)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rcx_v10 (UnityEngine.Object)+58]");
								ArinStandingLook.Show((Image)0, flag4);
								ArinStandingLook look = arinLobbyFlow.look;
								bool flag7 = (object)arinLobbyFlow.look == null;
								transform = null;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v272 @ rcx_v10 (UnityEngine.Object)+58]");
								obj = (UnityEngine.Object)0;
								if (!flag7)
								{
									bool flag8 = look.mask != null;
									bool flag9 = !flag8;
									transform = null;
									obj = look.mask;
									if (flag9)
									{
										goto IL_043c;
									}
									bool flag10 = (object)look.mask == null;
									transform = null;
									obj = look.mask;
									if (!flag10)
									{
										GameObject gameObject = look.mask.gameObject;
										bool flag11 = (object)gameObject == null;
										transform = null;
										obj = look.mask;
										if (!flag11)
										{
											bool activeSelf = gameObject.activeSelf;
											bool flag12 = activeSelf;
											transform = null;
											obj = gameObject;
											if (!flag12)
											{
												GameObject gameObject2 = look.mask.gameObject;
												bool flag13 = (object)gameObject2 == null;
												transform = null;
												obj = look.mask;
												if (flag13)
												{
													goto IL_0cfb;
												}
												gameObject2.SetActive(value: true);
												transform = null;
												obj = gameObject2;
											}
											goto IL_043c;
										}
									}
								}
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass53_0 obj3 = new _003C_003Ec__DisplayClass53_0();
					_003C_003E8__1 = obj3;
					obj = (UnityEngine.Object)(object)_003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj.m_CachedPtr = (IntPtr)_003C_003E4__this;
						obj = (UnityEngine.Object)(obj + 16);
						if ((object)_003C_003E4__this != null)
						{
							WaitForSeconds waitForSeconds = new WaitForSeconds(arinLobbyFlow.returnAfterFDelay);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 1;
							goto IL_0ef7;
						}
					}
				}
				goto IL_0cfb;
				IL_0ef7:
				return true;
				IL_0cfb:
				nint num2 = (nint)transform;
				Component component = (Component)obj;
				throw new NullReferenceException();
				IL_0ad1:
				DialogueManager dialogueManager2 = arinLobbyFlow.dialogueManager;
				UnityEngine.Object obj4;
				GameObject arinSD = default;
				Action<int> onDialogueLineStart = OpeningStageScript.Events(arinLobbyFlow.dialogueReturnAfterF, arinLobbyFlow.dialogueTrigger, (Transform)obj4, arinLobbyFlow.look, arinSD);
				bool flag14 = (object)arinLobbyFlow.dialogueManager == null;
				nint num3 = (nint)arinLobbyFlow.look;
				transform = (Transform)obj4;
				obj = (UnityEngine.Object)(object)arinLobbyFlow.dialogueReturnAfterF;
				if (!flag14)
				{
					dialogueManager2.OnDialogueLineStart = onDialogueLineStart;
					DialogueManager dialogueManager3 = arinLobbyFlow.dialogueManager;
					Action action = () =>
					{
						ArinLobbyFlow arinLobbyFlow2 = _003C_003E8__1._003C_003E4__this;
						if (arinLobbyFlow2.dialogueTrigger != null)
						{
							ArinLobbyFlow arinLobbyFlow3 = _003C_003E8__1._003C_003E4__this;
							if (arinLobbyFlow3.standing != null)
							{
								ArinLobbyFlow arinLobbyFlow4 = _003C_003E8__1._003C_003E4__this;
								if (arinLobbyFlow4.standing.activeSelf)
								{
									ArinLobbyFlow arinLobbyFlow5 = _003C_003E8__1._003C_003E4__this;
									arinLobbyFlow5.dialogueTrigger.FadeCharacter(arinLobbyFlow5.standing, fadeIn: false);
								}
							}
							if (_003C_003E8__1.manager != null && _003C_003E8__1.manager.activeSelf)
							{
								ArinLobbyFlow arinLobbyFlow6 = _003C_003E8__1._003C_003E4__this;
								arinLobbyFlow6.dialogueTrigger.FadeCharacter(_003C_003E8__1.manager, fadeIn: false);
							}
						}
						ArinLobbyFlow arinLobbyFlow7 = _003C_003E8__1._003C_003E4__this;
						arinLobbyFlow7._busy = false;
						ArinLobbyFlow arinLobbyFlow8 = _003C_003E8__1._003C_003E4__this;
						arinLobbyFlow8._returnTalkPending = false;
						if (DataManager.instance != null)
						{
							DataManager.instance.AutoSave();
						}
					};
					bool flag15 = (object)arinLobbyFlow.dialogueManager == null;
					num3 = unchecked((nint)null);
					transform = (Transform)0;
					obj = (UnityEngine.Object)(object)action;
					if (!flag15)
					{
						dialogueManager3.OnDialogueEnd = action;
						bool flag16 = (object)arinLobbyFlow.dialogueManager == null;
						num3 = unchecked((nint)null);
						transform = (Transform)0;
						obj = arinLobbyFlow.dialogueManager;
						if (!flag16)
						{
							arinLobbyFlow.dialogueManager.ShowDialogue(arinLobbyFlow.dialogueReturnAfterF);
							return false;
						}
					}
				}
				goto IL_0cfb;
				IL_0d79:
				return false;
				IL_0db3:
				obj = (UnityEngine.Object)(object)_003C_003E8__1;
				bool flag17 = _003C_003E8__1 == null;
				transform = null;
				if (!flag17)
				{
					_ = 0;
					if (!(obj4 != null))
					{
						goto IL_0ad1;
					}
					bool flag18 = (object)obj4 == null;
					transform = null;
					obj = obj4;
					if (!flag18)
					{
						IEnumerator enumerator = ((Transform)obj4).GetEnumerator();
						component = (Component)obj4;
						Component component2 = default;
						object obj13 = default;
						object obj15 = default;
						object obj17 = default;
						Component component3 = default;
						object obj26;
						while (true)
						{
							object obj12;
							object obj5;
							if ((object)component2 != null)
							{
								nint num4 = (nint)component2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v172 @ r10_v10 (Il2CppClass<UnityEngine.Component>)+12E]");
								if ((nint)0 >= (nint)0)
								{
									goto IL_074b;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v172 @ r10_v10 (Il2CppClass<UnityEngine.Component>)+B0]");
								obj5 = 0;
								object obj6 = null;
								while (true)
								{
									object obj7 = obj6 + obj6;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v890 @ r8_v23+v1341 @ rax_v85*8]");
									if (0 == (nint)typeof(IEnumerator))
									{
										break;
									}
									obj6++;
									object obj8 = obj6;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v172 @ r10_v10 (Il2CppClass<UnityEngine.Component>)+12E]");
									if ((nint)obj8 < 0)
									{
										continue;
									}
									goto IL_074b;
								}
								object obj9 = obj6 + obj6;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v890 @ r8_v23+8+v1399 @ rcx_v74*8]");
								object obj10 = (nint)0 << 4;
								object obj11 = obj10 + 312;
								obj12 = obj11 + num4;
								goto IL_0e77;
							}
							throw new NullReferenceException();
							IL_074b:
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
							obj12 = obj13;
							obj5 = 0;
							goto IL_0e77;
							IL_080c:
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
							object obj14 = obj15;
							object obj16 = 1;
							goto IL_0e9e;
							IL_0e77:
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1404 @ rdx_v33] (should have been resolved before IL gen)");
							if (obj17 == null)
							{
								break;
							}
							bool flag19 = (object)component2 == null;
							component = component2;
							if (!flag19)
							{
								nint num5 = (nint)component2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v610 @ r10_v11 (Il2CppClass<UnityEngine.Component>)+12E]");
								if ((nint)0 >= (nint)0)
								{
									goto IL_080c;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v610 @ r10_v11 (Il2CppClass<UnityEngine.Component>)+B0]");
								obj16 = 0;
								object obj18 = null;
								while (true)
								{
									object obj19 = obj18 + obj18;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1526 @ r8_v26+v1447 @ rax_v80*8]");
									if (0 == (nint)typeof(IEnumerator))
									{
										break;
									}
									obj18++;
									object obj20 = obj18;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v610 @ r10_v11 (Il2CppClass<UnityEngine.Component>)+12E]");
									if ((nint)obj20 < 0)
									{
										continue;
									}
									goto IL_080c;
								}
								object obj21 = obj18 + obj18;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1526 @ r8_v26+8+v1518 @ rcx_v66*8]");
								object obj22 = (nint)0 + (nint)1;
								object obj23 = obj22 << 4;
								object obj24 = obj23 + 312;
								obj14 = obj24 + num5;
								goto IL_0e9e;
							}
							throw new NullReferenceException();
							IL_0e9e:
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1525 @ rdx_v40] (should have been resolved before IL gen)");
							nint num6 = (nint)typeof(Transform);
							bool flag20 = (object)component3 == null;
							component = component3;
							if (!flag20)
							{
								num3 = (nint)component3;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v623 @ r8_v27 (Il2CppClass<UnityEngine.Transform>)+130]");
								object obj25 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v739 @ r9_v6 (Il2CppClass<System.Collections.IEnumerator>)+130]");
								nint num7 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v623 @ r8_v27 (Il2CppClass<UnityEngine.Transform>)+130]");
								bool flag21 = num7 < 0;
								obj26 = (object)(&component2);
								num2 = (nint)typeof(Transform);
								component = component3;
								if (!flag21)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v739 @ r9_v6 (Il2CppClass<System.Collections.IEnumerator>)+C8]");
									object obj27 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v754 @ rax_v73+FFFFFFF8+v753 @ rax_v72*8]");
									bool flag22 = 0 != (nint)typeof(Transform);
									obj26 = (object)(&component2);
									num2 = (nint)typeof(Transform);
									component = component3;
									if (!flag22)
									{
										GameObject gameObject3 = component3.gameObject;
										bool flag23 = (object)gameObject3 == null;
										obj26 = (object)(&component2);
										num2 = (nint)typeof(Transform);
										component = component3;
										if (!flag23)
										{
											gameObject3.SetActive(value: false);
											component = (Component)(object)gameObject3;
											continue;
										}
										throw new NullReferenceException();
									}
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							}
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18047AE10");
						Transform transform2 = ((Transform)obj4).Find("Manager");
						bool flag24 = transform2 != null;
						bool flag25 = !flag24;
						obj26 = (object)(&component2);
						if (flag25)
						{
							goto IL_0ad1;
						}
						_003C_003Ec__DisplayClass53_0 obj28 = _003C_003E8__1;
						bool flag26 = (object)transform2 == null;
						num3 = (nint)typeof(IEnumerator);
						obj26 = (object)(&component2);
						transform = null;
						obj = transform2;
						if (!flag26)
						{
							GameObject gameObject4 = transform2.gameObject;
							bool flag27 = _003C_003E8__1 == null;
							num3 = (nint)typeof(IEnumerator);
							obj26 = (object)(&component2);
							transform = null;
							obj = transform2;
							if (!flag27)
							{
								obj28.manager = gameObject4;
								obj26 = (object)(&component2);
								goto IL_0ad1;
							}
						}
					}
				}
				goto IL_0cfb;
				IL_0594:
				if (arinLobbyFlow.standing != null)
				{
					bool flag28 = (object)arinLobbyFlow.standing == null;
					transform = null;
					obj = arinLobbyFlow.standing;
					if (!flag28)
					{
						Transform transform3 = arinLobbyFlow.standing.transform;
						bool flag29 = (object)transform3 == null;
						transform = null;
						obj = arinLobbyFlow.standing;
						if (!flag29)
						{
							Transform parent = transform3.parent;
							obj4 = parent;
							goto IL_0db3;
						}
					}
					goto IL_0cfb;
				}
				obj4 = null;
				goto IL_0db3;
				IL_043c:
				ArinStandingLook look2 = arinLobbyFlow.look;
				if ((object)arinLobbyFlow.look != null)
				{
					if (!(look2.sunglasses != null))
					{
						goto IL_0594;
					}
					bool flag30 = (object)look2.sunglasses == null;
					transform = null;
					obj = look2.sunglasses;
					if (!flag30)
					{
						GameObject gameObject5 = look2.sunglasses.gameObject;
						bool flag31 = (object)gameObject5 == null;
						transform = null;
						obj = look2.sunglasses;
						if (!flag31)
						{
							bool activeSelf2 = gameObject5.activeSelf;
							if (!activeSelf2)
							{
								GameObject gameObject6 = look2.sunglasses.gameObject;
								bool flag32 = (object)gameObject6 == null;
								transform = null;
								obj = look2.sunglasses;
								if (flag32)
								{
									goto IL_0cfb;
								}
								gameObject6.SetActive(value: true);
							}
							goto IL_0594;
						}
					}
				}
				goto IL_0cfb;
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

		[Header("Lobby systems")]
		public DialogueManager dialogueManager;

		public DialogueTrigger dialogueTrigger;

		public FadeInOut fadeInOut;

		[Header("Arin")]
		[Tooltip("Dialogue standing CG (Canvas/Dialogue/StandingCG/Arin)")]
		public GameObject standing;

		public ArinStandingLook look;

		[Tooltip("Arin SD sitting in the lobby")]
		public GameObject lobbySD;

		[Tooltip("Gown SD in the women's changing room (while she gets ready)")]
		public GameObject changingRoomSD;

		[Tooltip("Gown SD in the hall (after the changing-room minigame); clickable")]
		public GameObject hallSD;

		public Button hallSDButton;

		[Tooltip("Gown cut shown while the player asks her to change")]
		public ComicCutPopup gownCut;

		[Tooltip("massage_call line (0-based) that shows / hides the gown cut")]
		public int gownCutShowLine;

		public int gownCutHideLine;

		[Header("Settings")]
		public string massageScene;

		public float lobbySDFadeTime;

		[Header("Dialogue files (Resources/Dialogue/...)")]
		public string dialogueCall;

		public string dialogueHall;

		public string dialogueNotCalled;

		[Tooltip("First 'massage ready' on her first visit (played once; remembered in PlayerData.seenTutorials)")]
		public string dialogueCallFirst;

		[Tooltip("Monologue after a long reception session made the player late for the massage")]
		public string dialogueLate;

		[Tooltip("Seconds after the lobby fades in before the late monologue")]
		public float lateNoticeDelay;

		[Tooltip("Talk on her first visit after an F (manager + Arin), as business opens")]
		public string dialogueReturnAfterF;

		[Tooltip("Seconds after the lobby fades in before that talk")]
		public float returnAfterFDelay;

		[Header("Alone-day notice")]
		[Tooltip("Seconds after the day's first lobby fade-in before the 'Arin is the only female customer' notice")]
		public float aloneNoticeDelay;

		[Tooltip("Distance of the notice from the top of the screen (1920 x 1080 units); it always starts at the screen's left edge")]
		public float aloneNoticeTop;

		[Header("START button hint")]
		[Tooltip("Lobby START button. Empty = the button named StartBtn. After Arin's first 'massage ready' scene it shimmers (StartButtonGlow) until clicked, only that once")]
		public Button startButton;

		private const string FirstCallSeenKey = "arin_massage_call_first";

		private const string StartGlowDoneKey = "start_button_glow_done";

		private bool _busy;

		private bool _returnTalkPending;

		public static ArinLobbyFlow Instance { get; private set; }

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

		public static bool IsCalledToday
		{
			get
			{
				//IL_0062: Expected Obj, but got I4
				PlayerData player = Player;
				if (player != null && player._shopState == 0)
				{
					object obj = player.arinCalledDay - player.daysSinceArinArrived;
					return obj == null;
				}
				return false;
			}
		}

		public static bool IsWaitingInHall
		{
			get
			{
				//IL_00ec: Expected I4, but got Obj
				PlayerData player = Player;
				PlayerData player2 = Player;
				if (player2 != null && player2._shopState == 0 && player2.arinCalledDay == player2.daysSinceArinArrived)
				{
					if (player != null)
					{
						if (player.lockerRoomDoneDay == player.daysSinceArinArrived)
						{
							return true;
						}
						return player.receptionPlayedToday;
					}
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				return false;
			}
		}

		public static bool ChangingRoomUsedToday
		{
			get
			{
				//IL_0009: Expected I4, but got Obj
				//IL_006e: Expected Obj, but got I
				bool flag = (byte)(int)Player != 0;
				if (!flag)
				{
					return flag;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal1 @ rax_v1 (System.Boolean)+158]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal1 @ rax_v1 (System.Boolean)+24]");
				if (num == 0)
				{
					return true;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal1 @ rax_v1 (System.Boolean)+260]");
				nint num2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal1 @ rax_v1 (System.Boolean)+24]");
				object obj = num2 - 0;
				return obj == null;
			}
		}

		public static AfterMassageSpot AfterMassageLocation => AfterMassageSpot.ChangingRoom;

		public static bool IsAfterMassage
		{
			get
			{
				//IL_0009: Expected I4, but got Obj
				//IL_0032: Expected Obj, but got I
				bool flag = (byte)(int)Player != 0;
				if (!flag)
				{
					return flag;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal1 @ rax_v1 (System.Boolean)+54]");
				object obj = -1;
				return obj == null;
			}
		}

		public static bool CanCall
		{
			get
			{
				//IL_00ad: Expected Obj, but got I4
				PlayerData player = Player;
				if (player != null && player._shopState == 0)
				{
					PlayerData player2 = Player;
					if (player2 != null && player2._shopState == 0)
					{
						object obj = player2.arinCalledDay - player2.daysSinceArinArrived;
						bool flag = obj == null;
						return !flag;
					}
					return true;
				}
				return false;
			}
		}

		private static bool ReturnAfterFDue
		{
			get
			{
				//IL_0153: Expected Obj, but got I4
				//IL_0177: Unknown result type (might be due to invalid IL or missing references)
				//IL_017c: Expected I4, but got Unknown
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C3F]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				PlayerData player = Player;
				if (player != null && player.opening && player._shopState == 0 && player.arinVisitCount >= 2 && (!(player.lastMassageResult != "F") || player.lastMassageResult == "rage") && player.lastMassageDay >= 0 && player.lastMassageDay < player.daysSinceArinArrived)
				{
					object obj = player.arinReturnAfterFDay - player.lastMassageDay;
					int num = player.arinReturnAfterFDay ^ player.lastMassageDay;
					int num2 = player.arinReturnAfterFDay ^ obj;
					int num3 = num & num2;
					bool flag = num3 < 0;
					bool flag2 = (nint)obj < 0;
					bool flag3 = obj == null;
					bool flag4 = flag2 != flag;
					return flag4 | flag3;
				}
				return false;
			}
		}

		private static bool IsFirstCall
		{
			get
			{
				PlayerData player = Player;
				if (player != null && player.arinVisitCount <= 1 && player.seenTutorials != null)
				{
					bool flag = ((List<object>)(object)player.seenTutorials).Contains((object)"arin_massage_call_first");
					return (byte)((flag ? 1u : 0u) ^ 1u) != 0;
				}
				return false;
			}
		}

		private void Awake()
		{
			Instance = this;
			if (hallSDButton != null)
			{
				Button button = hallSDButton;
				UnityAction call = OnHallArinClicked;
				button.onClick.AddListener(call);
			}
		}

		private void OnDestroy()
		{
			if (Instance == this)
			{
				Instance = null;
			}
		}

		private void Start()
		{
			//IL_00dd: Expected Obj, but got I4
			//IL_022a: Expected I, but got Obj
			//IL_0195: Expected I4, but got I8
			//IL_0112: Expected Obj, but got I4
			//IL_01c8: Expected Obj, but got I4
			//IL_01d1: Unknown result type (might be due to invalid IL or missing references)
			//IL_01d6: Expected Obj, but got Unknown
			//IL_01df: Unknown result type (might be due to invalid IL or missing references)
			//IL_01e4: Expected I4, but got Unknown
			//IL_0289: Expected I, but got Obj
			RefreshPlacement();
			UpdateStartGlow();
			PlayerData player = Player;
			if (player == null || !player.arinMassageLate || player._shopState != 0)
			{
				if (ReturnAfterFDue)
				{
					string path = "Dialogue/" + dialogueReturnAfterF;
					TextAsset textAsset = Resources.Load<TextAsset>(path);
					bool flag = textAsset != null;
					bool flag2 = !flag;
					object obj = 0;
					if (!flag2)
					{
						_returnTalkPending = true;
						_003CReturnAfterFRoutine_003Ed__53 obj2 = new _003CReturnAfterFRoutine_003Ed__53(0);
						obj2._003C_003E1__state = 0;
						obj2._003C_003E4__this = this;
						Coroutine coroutine = StartCoroutine(obj2);
						obj = 0;
					}
				}
				if (player == null || player._shopState != 0 || player.aloneDayNoticeShown)
				{
					return;
				}
				int num = (int)(player.currentDay & 0x80000003L);
				if ((player.aloneDayNoticeShown ? 1 : 0) < (false ? 1 : 0))
				{
					object obj3 = num - 1;
					object obj4 = obj3 | -4;
					num = obj4 + 1;
				}
				if (num != 1)
				{
					return;
				}
				nint num2 = (nint)typeof(_003CAloneDayNoticeRoutine_003Ed__54);
			}
			else
			{
				nint num2 = (nint)typeof(_003CLateRoutine_003Ed__55);
			}
			IEnumerator routine = null;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			_ = 0;
			Coroutine coroutine2 = StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CReturnAfterFRoutine_003Ed__53))]
		private IEnumerator ReturnAfterFRoutine()
		{
			_003CReturnAfterFRoutine_003Ed__53 obj = new _003CReturnAfterFRoutine_003Ed__53(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CAloneDayNoticeRoutine_003Ed__54))]
		private IEnumerator AloneDayNoticeRoutine()
		{
			_003CAloneDayNoticeRoutine_003Ed__54 obj = new _003CAloneDayNoticeRoutine_003Ed__54(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CLateRoutine_003Ed__55))]
		private IEnumerator LateRoutine()
		{
			_003CLateRoutine_003Ed__55 obj = new _003CLateRoutine_003Ed__55(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public void RefreshPlacement()
		{
			//IL_0041: Expected Obj, but got I4
			//IL_0135: Expected Obj, but got I4
			//IL_0192: Expected Obj, but got I4
			//IL_0184: Expected Obj, but got I4
			PlayerData player = Player;
			bool flag2;
			if (player != null && player._shopState == 0)
			{
				object obj = player.arinCalledDay - player.daysSinceArinArrived;
				bool flag = obj == null;
				flag2 = flag;
			}
			else
			{
				flag2 = false;
			}
			PlayerData player2 = Player;
			PlayerData player3 = Player;
			bool flag3 = player3 != null && player3._shopState == 0 && player3.arinCalledDay == player3.daysSinceArinArrived && (player2.lockerRoomDoneDay == player2.daysSinceArinArrived || player2.receptionPlayedToday);
			PlayerData player4 = Player;
			bool flag4;
			if (player4 == null)
			{
				flag4 = false;
			}
			else
			{
				object obj2 = player4.arinWentHomeDay - player4.daysSinceArinArrived;
				bool flag5 = obj2 == null;
				flag4 = flag5;
			}
			PlayerData player5 = Player;
			object obj3 = ((player5 == null || player5._shopState != 1) ? ((object)0) : ((object)((flag4 ? 1 : 0) ^ 1)));
			bool flag6 = !flag4;
			if (!flag6)
			{
				bool flag7 = lobbySD != null;
				flag6 = !flag7;
				if (!flag6)
				{
					flag6 = (object)lobbySD == null;
					lobbySD.SetActive(value: false);
				}
			}
			if (!flag6 && lobbySD != null)
			{
				lobbySD.SetActive(value: false);
			}
			if (changingRoomSD != null)
			{
				bool active;
				if (flag2 && !flag3)
				{
					active = true;
				}
				else
				{
					bool flag8 = obj3 == null;
					active = !flag8;
				}
				changingRoomSD.SetActive(active);
			}
			if (hallSD != null)
			{
				hallSD.SetActive(flag3);
			}
		}

		public void PrepareDailyLook()
		{
			if (look != null)
			{
				look.ApplyDaily();
			}
		}

		public void PrepareLobbyTalk()
		{
			if (look != null)
			{
				look.ApplyDaily();
				ArinStandingLook arinStandingLook = look;
				if (arinStandingLook.sunglasses != null)
				{
					GameObject gameObject = arinStandingLook.sunglasses.gameObject;
					if (gameObject.activeSelf)
					{
						GameObject gameObject2 = arinStandingLook.sunglasses.gameObject;
						gameObject2.SetActive(value: false);
					}
				}
			}
			SpeakerFocus.Suspended = true;
		}

		private void ShowStanding(bool gownLook)
		{
			if (!gownLook)
			{
				PrepareLobbyTalk();
			}
			else
			{
				if (look != null)
				{
					look.ApplyGown();
				}
				SpeakerFocus.Suspended = true;
			}
			if (dialogueTrigger != null && standing != null)
			{
				dialogueTrigger.FadeCharacter(standing, fadeIn: true);
			}
		}

		private void HideStanding()
		{
			if (dialogueTrigger != null && standing != null)
			{
				dialogueTrigger.FadeCharacter(standing, fadeIn: false);
			}
		}

		public Action<int> FaceEvents(string dialogueFile)
		{
			ArinFaceScript._003C_003Ec__DisplayClass2_0 CS_0024_003C_003E8__locals8 = new ArinFaceScript._003C_003Ec__DisplayClass2_0();
			if (CS_0024_003C_003E8__locals8 != null)
			{
				CS_0024_003C_003E8__locals8.look = look;
				if (CS_0024_003C_003E8__locals8.look != null)
				{
					List<string> faces = ArinFaceScript.Load(dialogueFile);
					CS_0024_003C_003E8__locals8.faces = faces;
					if (CS_0024_003C_003E8__locals8.faces != null)
					{
						return (int line) =>
						{
							if (line >= 0)
							{
								List<string> list = CS_0024_003C_003E8__locals8.faces;
								if (line < list._size)
								{
									string value = list[line];
									if (!string.IsNullOrEmpty(value))
									{
										string spec = CS_0024_003C_003E8__locals8.faces[line];
										ArinFaceScript.Apply(CS_0024_003C_003E8__locals8.look, spec);
									}
								}
							}
						};
					}
				}
				return null;
			}
			return (Action<int>)(object)new NullReferenceException();
		}

		public void CallArin()
		{
			if (_busy || !(this.dialogueManager != null))
			{
				return;
			}
			PlayerData player = Player;
			DialogueManager dialogueManager3;
			string fileName;
			if (player != null && player.arinVisitCount <= 1 && player.seenTutorials != null && !((List<object>)(object)player.seenTutorials).Contains((object)"arin_massage_call_first"))
			{
				string path = "Dialogue/" + dialogueCallFirst;
				TextAsset textAsset = Resources.Load<TextAsset>(path);
				if (textAsset != null)
				{
					_busy = true;
					PrepareLobbyTalk();
					Transform cgRoot;
					if (standing != null)
					{
						Transform transform = standing.transform;
						Transform parent = transform.parent;
						cgRoot = parent;
					}
					else
					{
						cgRoot = null;
					}
					DialogueManager dialogueManager = this.dialogueManager;
					GameObject arinSD = default;
					Action<int> onDialogueLineStart = OpeningStageScript.Events(dialogueCallFirst, dialogueTrigger, cgRoot, look, arinSD);
					dialogueManager.OnDialogueLineStart = onDialogueLineStart;
					DialogueManager dialogueManager2 = this.dialogueManager;
					Action onDialogueEnd = () =>
					{
						if (standing != null && standing.activeSelf)
						{
							HideStanding();
						}
						PlayerData player2 = Player;
						if (player2 != null)
						{
							if (!((List<object>)(object)player2.seenTutorials).Contains((object)"arin_massage_call_first"))
							{
								player2.seenTutorials.Add("arin_massage_call_first");
							}
							player2.arinCalledDay = player2.daysSinceArinArrived;
						}
						Coroutine coroutine = StartCoroutine(new _003CFadeOutLobbySD_003Ed__66(0)
						{
							_003C_003E1__state = 0,
							_003C_003E4__this = this
						});
					};
					dialogueManager2.OnDialogueEnd = onDialogueEnd;
					dialogueManager3 = this.dialogueManager;
					fileName = dialogueCallFirst;
					goto IL_031c;
				}
			}
			_busy = true;
			ShowStanding(gownLook: false);
			Action<int> action = FaceEvents(dialogueCall);
			Action<int> faces = action;
			DialogueManager dialogueManager4 = this.dialogueManager;
			Action<int> onDialogueLineStart2 = (int line) =>
			{
				Action<int> action2 = faces;
				if (faces != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v30 @ rcx_v2 (System.Action`1<System.Int32>)+18] (should have been resolved before IL gen)");
				}
				ArinLobbyFlow arinLobbyFlow = this;
				if (arinLobbyFlow.gownCut != null)
				{
					ArinLobbyFlow arinLobbyFlow2 = this;
					if (line != arinLobbyFlow2.gownCutShowLine)
					{
						if (line == arinLobbyFlow2.gownCutHideLine)
						{
							arinLobbyFlow2.gownCut.Hide();
						}
					}
					else
					{
						ComicCutPopup comicCutPopup = arinLobbyFlow2.gownCut;
						arinLobbyFlow2.gownCut.Init();
						comicCutPopup.IsShown = true;
						GameObject gameObject = arinLobbyFlow2.gownCut.gameObject;
						gameObject.SetActive(value: true);
						Vector2 vector = default;
						float a = default;
						float time = default;
						bool easeOut = default;
						IEnumerator routine = arinLobbyFlow2.gownCut.Animate(vector, vector, 0f, a, time, easeOut);
						if (comicCutPopup._anim != null)
						{
							arinLobbyFlow2.gownCut.StopCoroutine(comicCutPopup._anim);
						}
						Coroutine anim = arinLobbyFlow2.gownCut.StartCoroutine(routine);
						comicCutPopup._anim = anim;
					}
				}
			};
			dialogueManager4.OnDialogueLineStart = onDialogueLineStart2;
			DialogueManager dialogueManager5 = this.dialogueManager;
			Action onDialogueEnd2 = () =>
			{
				ArinLobbyFlow arinLobbyFlow = this;
				if (arinLobbyFlow.gownCut != null)
				{
					ArinLobbyFlow arinLobbyFlow2 = this;
					arinLobbyFlow2.gownCut.Hide();
				}
				HideStanding();
				PlayerData player2 = Player;
				if (player2 != null)
				{
					player2.arinCalledDay = player2.daysSinceArinArrived;
				}
				_003CFadeOutLobbySD_003Ed__66 routine = new _003CFadeOutLobbySD_003Ed__66(0)
				{
					_003C_003E1__state = 0,
					_003C_003E4__this = this
				};
				Coroutine coroutine = StartCoroutine(routine);
			};
			dialogueManager5.OnDialogueEnd = onDialogueEnd2;
			dialogueManager3 = this.dialogueManager;
			fileName = dialogueCall;
			goto IL_031c;
			IL_031c:
			dialogueManager3.ShowDialogue(fileName);
		}

		private void CallArinFirst()
		{
			_busy = true;
			PrepareLobbyTalk();
			Transform cgRoot;
			if (standing != null)
			{
				Transform transform = standing.transform;
				Transform parent = transform.parent;
				cgRoot = parent;
			}
			else
			{
				cgRoot = null;
			}
			DialogueManager dialogueManager = this.dialogueManager;
			GameObject arinSD = default;
			Action<int> onDialogueLineStart = OpeningStageScript.Events(dialogueCallFirst, dialogueTrigger, cgRoot, look, arinSD);
			dialogueManager.OnDialogueLineStart = onDialogueLineStart;
			DialogueManager dialogueManager2 = this.dialogueManager;
			Action onDialogueEnd = () =>
			{
				if (standing != null && standing.activeSelf)
				{
					HideStanding();
				}
				PlayerData player = Player;
				if (player != null)
				{
					if (!((List<object>)(object)player.seenTutorials).Contains((object)"arin_massage_call_first"))
					{
						player.seenTutorials.Add("arin_massage_call_first");
					}
					player.arinCalledDay = player.daysSinceArinArrived;
				}
				Coroutine coroutine = StartCoroutine(new _003CFadeOutLobbySD_003Ed__66(0)
				{
					_003C_003E1__state = 0,
					_003C_003E4__this = this
				});
			};
			dialogueManager2.OnDialogueEnd = onDialogueEnd;
			this.dialogueManager.ShowDialogue(dialogueCallFirst);
		}

		[IteratorStateMachine(typeof(_003CFadeOutLobbySD_003Ed__66))]
		private IEnumerator FadeOutLobbySD()
		{
			_003CFadeOutLobbySD_003Ed__66 obj = new _003CFadeOutLobbySD_003Ed__66(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private void UpdateStartGlow()
		{
			PlayerData player = Player;
			bool flag2;
			if (player != null && player.seenTutorials != null)
			{
				PlayerData player2 = Player;
				if (player2 != null && player2._shopState == 0 && player2.arinCalledDay == player2.daysSinceArinArrived && ((List<object>)(object)player.seenTutorials).Contains((object)"arin_massage_call_first"))
				{
					bool flag = ((List<object>)(object)player.seenTutorials).Contains((object)"start_button_glow_done");
					flag2 = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
					goto IL_0163;
				}
			}
			flag2 = false;
			goto IL_0163;
			IL_0163:
			Button button = StartButton();
			if (button != null)
			{
				StartButtonGlow.SetOn(button, flag2);
			}
		}

		private Button StartButton()
		{
			//IL_0053: Expected Obj, but got I4
			//IL_005c: Expected Obj, but got I4
			//IL_0187: Unknown result type (might be due to invalid IL or missing references)
			//IL_018c: Expected Obj, but got Unknown
			if (startButton == null)
			{
				Button[] array = UnityEngine.Object.FindObjectsByType<Button>(FindObjectsInactive.Include, FindObjectsSortMode.None);
				bool flag = array == null;
				object obj = 0;
				object obj2 = 0;
				if (!flag)
				{
					object obj3 = default;
					while (true)
					{
						if ((nint)obj2 < array.Length)
						{
							if ((object)array[obj] == null)
							{
								break;
							}
							string text = array[obj].name;
							if (!(text == "StartBtn"))
							{
								goto IL_017e;
							}
							GameObject gameObject = array[obj].gameObject;
							if ((object)gameObject == null)
							{
								break;
							}
							Scene scene = gameObject.scene;
							GameObject gameObject2 = base.gameObject;
							if ((object)gameObject2 == null)
							{
								break;
							}
							Scene scene2 = gameObject2.scene;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B8AB00");
							if (obj3 == null)
							{
								goto IL_017e;
							}
							startButton = array[obj];
						}
						return startButton;
						IL_017e:
						obj++;
						obj2 = obj;
					}
				}
				return (Button)(object)new NullReferenceException();
			}
			return startButton;
		}

		public void OnStartClicked()
		{
			if (_busy)
			{
				return;
			}
			PlayerData player = Player;
			if (player != null && player._shopState == 0)
			{
				PlayerData player2 = Player;
				if (player2 == null || player2._shopState != 0 || player2.arinCalledDay != player2.daysSinceArinArrived)
				{
					if (this.dialogueManager != null)
					{
						DialogueManager dialogueManager = this.dialogueManager;
						dialogueManager.OnDialogueLineStart = null;
						DialogueManager dialogueManager2 = this.dialogueManager;
						dialogueManager2.OnDialogueEnd = null;
						this.dialogueManager.ShowDialogue(dialogueNotCalled);
					}
					return;
				}
			}
			LoadMassageRoom();
		}

		public void OnHallArinClicked()
		{
			if (!_busy && this.dialogueManager != null)
			{
				_busy = true;
				ShowStanding(gownLook: true);
				DialogueManager dialogueManager = this.dialogueManager;
				Action<int> onDialogueLineStart = FaceEvents(dialogueHall);
				dialogueManager.OnDialogueLineStart = onDialogueLineStart;
				DialogueManager dialogueManager2 = this.dialogueManager;
				Action onDialogueEnd = LoadMassageRoom;
				dialogueManager2.OnDialogueEnd = onDialogueEnd;
				this.dialogueManager.ShowDialogue(dialogueHall);
			}
		}

		private void LoadMassageRoom()
		{
			_busy = true;
			PlayerData player = Player;
			if (player != null && player.seenTutorials != null && !((List<object>)(object)player.seenTutorials).Contains((object)"start_button_glow_done"))
			{
				player.seenTutorials.Add("start_button_glow_done");
			}
			Button button = StartButton();
			if (button != null)
			{
				StartButtonGlow.SetOn(button, on: false);
			}
			if (fadeInOut != null)
			{
			}
			if (FadeInOut.Instance == null)
			{
				SceneManager.LoadScene(massageScene);
			}
			else
			{
				FadeInOut.Instance.FadeOutAndLoadScene(massageScene);
			}
		}

		public ArinLobbyFlow()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C51]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			gownCutShowLine = 1;
			gownCutHideLine = 2;
			massageScene = "MassageRoom";
			lobbySDFadeTime = 0.6f;
			dialogueCall = "Arin/massage_call";
			dialogueHall = "Arin/hall_go";
			dialogueNotCalled = "Arin/start_not_called";
			dialogueCallFirst = "Arin/massage_call_first";
			dialogueLate = "Arin/late_notice";
			lateNoticeDelay = 1.2f;
			dialogueReturnAfterF = "Arin/return_after_f";
			returnAfterFDelay = 1f;
			aloneNoticeDelay = 1f;
			aloneNoticeTop = 100f;
		}
	}
}

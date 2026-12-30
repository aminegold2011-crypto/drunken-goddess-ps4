using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using WRMY.Lobby;
using Debug = UnityEngine.Debug;

namespace LockerMiniGame
{
	[RequireComponent(typeof(Button))]
	public class WomenRoomGate : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass18_0
		{
			public bool closed;

			public WomenRoomGate _003C_003E4__this;

			internal void _003CBargeIn_003Eb__0()
			{
				closed = true;
			}

			internal void _003CBargeIn_003Eb__1()
			{
				WomenRoomGate womenRoomGate = _003C_003E4__this;
				womenRoomGate._busy = false;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass22_0
		{
			public Image spot;

			public Sprite ownSprite;

			public WomenRoomGate _003C_003E4__this;

			internal void _003CBlocked_003Eb__0()
			{
				if (spot != null && ownSprite != null)
				{
					spot.sprite = ownSprite;
				}
				WomenRoomGate womenRoomGate = _003C_003E4__this;
				womenRoomGate._busy = false;
			}
		}

		[CompilerGenerated]
		private sealed class _003CBargeIn_003Ed__18 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public WomenRoomGate _003C_003E4__this;

			public PlayerData p;

			private _003C_003Ec__DisplayClass18_0 _003C_003E8__1;

			private Transform _003Cguests_003E5__2;

			private List<GameObject> _003Chidden_003E5__3;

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
			public _003CBargeIn_003Ed__18(int _003C_003E1__state)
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
				//IL_0903: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_02a6: Expected I4, but got I8
				//IL_0955: Unknown result type (might be due to invalid IL or missing references)
				//IL_095a: Expected Obj, but got Unknown
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_028d: Expected I4, but got I8
				//IL_0325: Expected Obj, but got I4
				//IL_0338: Expected Obj, but got I4
				//IL_006e: Expected I4, but got I8
				//IL_102a: Expected I4, but got Obj
				//IL_1004: Expected Obj, but got Ref
				//IL_0b96: Unknown result type (might be due to invalid IL or missing references)
				//IL_0b9b: Expected Obj, but got Unknown
				//IL_04c5: Unknown result type (might be due to invalid IL or missing references)
				//IL_04ca: Expected Obj, but got Unknown
				//IL_0e50: Unknown result type (might be due to invalid IL or missing references)
				//IL_0e55: Expected Obj, but got Unknown
				WomenRoomGate womenRoomGate = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				object obj;
				Transform transform5;
				Transform transform6;
				Component component;
				if (!flag)
				{
					component = (Component)(_003C_003E1__state - 1);
					if (!flag)
					{
						component = (Component)(component - 1);
						if (flag)
						{
							_003C_003E1__state = -1;
							obj = null;
							goto IL_077b;
						}
						if ((nint)component != 1)
						{
							goto IL_0270;
						}
						_003C_003E1__state = -1;
						MapClickGuard.Hold(0.3f);
						bool flag2 = _003Cguests_003E5__2 != null;
						bool flag3 = !flag2;
						component = _003Cguests_003E5__2;
						if (flag3)
						{
							goto IL_0118;
						}
						component = _003Cguests_003E5__2;
						if ((object)_003Cguests_003E5__2 != null)
						{
							GameObject gameObject = _003Cguests_003E5__2.gameObject;
							if ((object)gameObject != null)
							{
								gameObject.SetActive(value: false);
								goto IL_0118;
							}
						}
					}
					else
					{
						_003C_003E1__state = -1;
						MapClickGuard.Hold(0.3f);
						_003C_003Ec__DisplayClass18_0 obj2 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							obj2.closed = false;
							DialogueTrigger dialogueTrigger = UnityEngine.Object.FindAnyObjectByType<DialogueTrigger>();
							Transform[] array = UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
							bool flag4 = array == null;
							component = (Component)1;
							Transform transform = null;
							Transform transform2 = null;
							Component component2 = (Component)1;
							if (!flag4)
							{
								GameObject arinSD = default;
								while (true)
								{
									Transform transform3;
									if ((nint)transform2 < array.Length)
									{
										if ((nint)transform >= array.Length)
										{
											break;
										}
										transform3 = array[(object)transform];
										bool flag5 = (object)array[(object)transform] == null;
										component = component2;
										if (!flag5)
										{
											string name = array[(object)transform].name;
											bool flag6 = name == "StandingCG";
											bool flag7 = !flag6;
											component2 = (Component)(object)name;
											if (flag7)
											{
												goto IL_04bc;
											}
											Transform parent = array[(object)transform].parent;
											bool flag8 = parent != null;
											bool flag9 = !flag8;
											component2 = parent;
											if (flag9)
											{
												goto IL_04bc;
											}
											Transform parent2 = array[(object)transform].parent;
											bool flag10 = (object)parent2 == null;
											component = array[(object)transform];
											if (!flag10)
											{
												string name2 = parent2.name;
												bool flag11 = name2 != "Dialogue";
												component2 = (Component)(object)name2;
												if (flag11)
												{
													goto IL_04bc;
												}
												goto IL_102a;
											}
										}
										goto IL_0f7b;
									}
									transform3 = null;
									goto IL_102a;
									IL_102a:
									if (!(dialogueTrigger != null) || transform3 == null)
									{
										bool flag12 = dialogueTrigger != null;
										string text = "DialogueTrigger";
										if (flag12)
										{
											text = "Canvas/Dialogue/StandingCG";
										}
										string message = "[Women's Room Event] No " + text + ": the shake effects are skipped.";
										Debug.LogWarning(message);
									}
									string text2;
									string text3;
									if (dialogueTrigger != null && transform3 != null)
									{
										bool flag13 = (object)_003C_003E4__this == null;
										component = transform3;
										if (flag13)
										{
											goto IL_0f7b;
										}
										Action<int> action = OpeningStageScript.Events(womenRoomGate.dialogueBarge, dialogueTrigger, transform3, null, arinSD);
										bool flag14 = action == null;
										Transform transform4 = (Transform)(object)action;
										component = (Component)(object)womenRoomGate.dialogueBarge;
										if (!flag14)
										{
											text2 = "[Women's Room Event] Barge-in: ";
											transform4 = (Transform)(object)action;
											text3 = "screen / box shake on";
											goto IL_067c;
										}
									}
									else
									{
										Transform transform4 = null;
									}
									if ((object)_003C_003E4__this != null)
									{
										text3 = "NO stage events (" + womenRoomGate.dialogueBarge + "_stage.csv not loaded)";
										text2 = "[Women's Room Event] Barge-in: ";
										goto IL_067c;
									}
									goto IL_0f7b;
									IL_067c:
									string message2 = text2 + text3;
									Debug.Log(message2);
									if ((object)_003C_003E4__this != null)
									{
										goto IL_06ba;
									}
									goto IL_0f7b;
									IL_04bc:
									transform = (Transform)(transform + 1);
									transform2 = transform;
								}
								goto IL_101c;
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass18_0 obj3 = new _003C_003Ec__DisplayClass18_0();
					_003C_003E8__1 = obj3;
					component = (Component)(object)_003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						_ = _003C_003E4__this;
						component = (Component)(component + 24);
						if ((object)_003C_003E4__this != null)
						{
							womenRoomGate._busy = true;
							component = (Component)(object)p;
							if (p != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rcx_v7 (UnityEngine.Component)+24]");
								_ = 0;
								MapManager mapManager = womenRoomGate.mapManager;
								if ((object)womenRoomGate.mapManager != null)
								{
									if (!(mapManager.WLCanvasGroup != null))
									{
										transform5 = null;
										transform6 = null;
										goto IL_10b0;
									}
									MapManager mapManager2 = womenRoomGate.mapManager;
									bool flag15 = (object)womenRoomGate.mapManager == null;
									component = mapManager.WLCanvasGroup;
									if (!flag15)
									{
										component = mapManager2.WLCanvasGroup;
										if ((object)mapManager2.WLCanvasGroup != null)
										{
											Transform transform7 = mapManager2.WLCanvasGroup.transform;
											if ((object)transform7 != null)
											{
												transform6 = transform7.Find(womenRoomGate.eventGuestsPath);
												transform5 = null;
												goto IL_10b0;
											}
										}
									}
								}
							}
						}
					}
				}
				goto IL_0f7b;
				IL_10b0:
				_003Cguests_003E5__2 = transform6;
				if (!(_003Cguests_003E5__2 != null))
				{
					goto IL_0b77;
				}
				component = _003Cguests_003E5__2;
				if ((object)_003Cguests_003E5__2 != null)
				{
					GameObject gameObject2 = _003Cguests_003E5__2.gameObject;
					if ((object)gameObject2 != null)
					{
						gameObject2.SetActive(value: true);
						goto IL_0b77;
					}
				}
				goto IL_0f7b;
				IL_077b:
				_003C_003Ec__DisplayClass18_0 obj4 = _003C_003E8__1;
				if (_003C_003E8__1 == null)
				{
					goto IL_0f7b;
				}
				if (!obj4.closed)
				{
					_003C_003E2__current = obj;
					_003C_003E1__state = 2;
				}
				else
				{
					if ((object)_003C_003E4__this == null || (object)womenRoomGate.mapManager == null)
					{
						goto IL_0f7b;
					}
					womenRoomGate.mapManager.MoveTo("hall");
					if (womenRoomGate.playerManager != null && !string.IsNullOrEmpty(womenRoomGate.doorSpotKey))
					{
						if ((object)womenRoomGate.playerManager == null)
						{
							goto IL_0f7b;
						}
						womenRoomGate.playerManager.ShowPlayer(womenRoomGate.doorSpotKey);
					}
					IEnumerator enumerator = _003C_003E4__this.WaitForMove();
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 3;
				}
				goto IL_10a2;
				IL_0270:
				return false;
				IL_06ba:
				if ((object)womenRoomGate.dialogueManager != null)
				{
					DialogueManager dialogueManager = womenRoomGate.dialogueManager;
					Action onDialogueEnd = () =>
					{
						_003C_003E8__1.closed = true;
					};
					if ((object)womenRoomGate.dialogueManager != null)
					{
						dialogueManager.OnDialogueEnd = onDialogueEnd;
						if ((object)womenRoomGate.dialogueManager != null)
						{
							womenRoomGate.dialogueManager.ShowDialogue(womenRoomGate.dialogueBarge);
							obj = null;
							goto IL_077b;
						}
					}
				}
				goto IL_0f7b;
				IL_10a2:
				return true;
				IL_101c:
				IndexOutOfRangeException ex = new IndexOutOfRangeException();
				return (byte)(int)ex != 0;
				IL_0f7b:
				throw new NullReferenceException();
				IL_0118:
				if (_003Chidden_003E5__3 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					List<object>.Enumerator enumerator2 = default;
					UnityEngine.Object obj5 = default;
					while (enumerator2.MoveNext())
					{
						if (obj5 != null)
						{
							if ((object)obj5 == null)
							{
								throw new NullReferenceException();
							}
							((GameObject)obj5).SetActive(true);
						}
					}
					((List<GameObject>.Enumerator*)(&enumerator2))->Dispose();
					bool flag16 = (object)_003C_003E4__this == null;
					component = (Component)(&enumerator2);
					if (!flag16 && (object)womenRoomGate.dialogueManager != null)
					{
						_ = 0;
						DialogueManager dialogueManager2 = womenRoomGate.dialogueManager;
						Action onDialogueEnd2 = () =>
						{
							WomenRoomGate womenRoomGate2 = _003C_003E8__1._003C_003E4__this;
							womenRoomGate2._busy = false;
						};
						if ((object)womenRoomGate.dialogueManager != null)
						{
							dialogueManager2.OnDialogueEnd = onDialogueEnd2;
							if ((object)womenRoomGate.dialogueManager != null)
							{
								womenRoomGate.dialogueManager.ShowDialogue(womenRoomGate.dialogueBargeAfter);
								goto IL_0270;
							}
						}
					}
				}
				goto IL_0f7b;
				IL_0b77:
				List<GameObject> list = new List<GameObject>();
				_003Chidden_003E5__3 = list;
				component = (Component)(this + 64);
				MapManager mapManager3 = womenRoomGate.mapManager;
				if ((object)womenRoomGate.mapManager != null)
				{
					if (mapManager3.WLCanvasGroup != null && womenRoomGate.eventHiddenPaths != null)
					{
						string[] eventHiddenPaths = womenRoomGate.eventHiddenPaths;
						component = mapManager3.WLCanvasGroup;
						for (; (nint)transform5 < eventHiddenPaths.Length; transform5 = (Transform)(transform5 + 1))
						{
							if ((nint)transform5 < eventHiddenPaths.Length)
							{
								MapManager mapManager4 = womenRoomGate.mapManager;
								if ((object)womenRoomGate.mapManager != null && (object)mapManager4.WLCanvasGroup != null)
								{
									Transform transform8 = mapManager4.WLCanvasGroup.transform;
									if ((object)transform8 != null)
									{
										Transform transform9 = transform8.Find(eventHiddenPaths[(object)transform5]);
										bool flag17 = transform9 != null;
										bool flag18 = !flag17;
										component = transform9;
										if (flag18)
										{
											continue;
										}
										bool flag19 = (object)transform9 == null;
										component = transform9;
										if (!flag19)
										{
											GameObject gameObject3 = transform9.gameObject;
											bool flag20 = (object)gameObject3 == null;
											component = transform9;
											if (!flag20)
											{
												bool activeSelf = gameObject3.activeSelf;
												bool flag21 = !activeSelf;
												component = (Component)(object)gameObject3;
												if (flag21)
												{
													continue;
												}
												GameObject gameObject4 = transform9.gameObject;
												bool flag22 = (object)gameObject4 == null;
												component = transform9;
												if (!flag22)
												{
													gameObject4.SetActive(value: false);
													GameObject gameObject5 = transform9.gameObject;
													bool flag23 = _003Chidden_003E5__3 == null;
													component = transform9;
													if (!flag23)
													{
														_003Chidden_003E5__3.Add(gameObject5);
														component = (Component)(object)_003Chidden_003E5__3;
														continue;
													}
												}
											}
										}
									}
								}
								goto IL_0f7b;
							}
							goto IL_101c;
						}
					}
					if (ArinLobbyFlow.Instance != null)
					{
						if ((object)ArinLobbyFlow.Instance == null)
						{
							goto IL_0f7b;
						}
						ArinLobbyFlow.Instance.RefreshPlacement();
					}
					if ((object)womenRoomGate.mapManager != null)
					{
						womenRoomGate.mapManager.MoveTo(womenRoomGate.mapName);
						if (womenRoomGate.playerManager != null)
						{
							string playerKey = _003C_003E4__this.SpotKey();
							if ((object)womenRoomGate.playerManager == null)
							{
								goto IL_0f7b;
							}
							womenRoomGate.playerManager.ShowPlayer(playerKey);
						}
						IEnumerator enumerator3 = _003C_003E4__this.WaitForMove();
						_003C_003E2__current = enumerator3;
						_003C_003E1__state = 1;
						goto IL_10a2;
					}
				}
				goto IL_0f7b;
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
		private sealed class _003CBlocked_003Ed__22 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public WomenRoomGate _003C_003E4__this;

			private _003C_003Ec__DisplayClass22_0 _003C_003E8__1;

			public string dialogue;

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
			public _003CBlocked_003Ed__22(int _003C_003E1__state)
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
				//IL_04dd: Expected I4, but got I8
				//IL_063d: Expected I4, but got Obj
				//IL_0513: Expected Obj, but got I
				//IL_067a: Expected Obj, but got I
				//IL_05d1: Expected Obj, but got I
				//IL_0142: Expected Obj, but got I
				//IL_038f: Expected Obj, but got I
				//IL_042d: Expected Obj, but got I
				//IL_03bd: Expected Obj, but got I
				//IL_0480: Expected Obj, but got I
				//IL_0411: Expected Obj, but got I
				//IL_0411: Expected Obj, but got I
				Component component = _003C_003E4__this;
				_003C_003Ec__DisplayClass22_0 obj3;
				Image spot;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass22_0 obj = new _003C_003Ec__DisplayClass22_0();
					_003C_003E8__1 = obj;
					_003C_003Ec__DisplayClass22_0 obj2 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						obj2._003C_003E4__this = _003C_003E4__this;
						if ((object)_003C_003E4__this != null)
						{
							_ = 1;
							obj3 = _003C_003E8__1;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+48]");
							if (string.IsNullOrEmpty((string)0))
							{
								goto IL_01d4;
							}
							Transform transform = _003C_003E4__this.transform;
							if ((object)transform != null)
							{
								Transform parent = transform.parent;
								if (!(parent != null))
								{
									goto IL_01d4;
								}
								Transform transform2 = _003C_003E4__this.transform;
								if ((object)transform2 != null)
								{
									Transform parent2 = transform2.parent;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+48]");
									string n = "Player_" + (string)0;
									if ((object)parent2 != null)
									{
										Transform transform3 = parent2.Find(n);
										if (!(transform3 != null))
										{
											goto IL_01d4;
										}
										if ((object)transform3 != null)
										{
											spot = transform3.GetComponent<Image>();
											goto IL_068c;
										}
									}
								}
							}
						}
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_05d6;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0501;
					}
				}
				goto IL_062f;
				IL_01d4:
				spot = null;
				goto IL_068c;
				IL_062f:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_06ab:
				_003C_003Ec__DisplayClass22_0 obj4;
				Sprite ownSprite;
				obj4.ownSprite = ownSprite;
				Sprite sprite = _003C_003E4__this.FacingDoorSprite();
				_003C_003Ec__DisplayClass22_0 obj5 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (obj5.spot != null && sprite != null)
					{
						_003C_003Ec__DisplayClass22_0 obj6 = _003C_003E8__1;
						if (_003C_003E8__1 == null || (object)obj6.spot == null)
						{
							goto IL_062f;
						}
						obj6.spot.sprite = sprite;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+28]");
					if ((UnityEngine.Object)0 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+48]");
						if (!string.IsNullOrEmpty((string)0))
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+28]");
							if ((nint)0 == 0)
							{
								goto IL_062f;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+28]");
							nint num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+48]");
							((PlayerManager)num).ShowPlayer((string)0);
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+28]");
					if (!((UnityEngine.Object)0 != null))
					{
						goto IL_0501;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+28]");
					if ((nint)0 != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+28]");
						IEnumerator enumerator = ((PlayerManager)0).WaitUntilArrived();
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						return true;
					}
				}
				goto IL_062f;
				IL_068c:
				if (_003C_003E8__1 != null)
				{
					obj3.spot = spot;
					obj4 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						if (!(obj4.spot != null))
						{
							ownSprite = null;
							goto IL_06ab;
						}
						_003C_003Ec__DisplayClass22_0 obj7 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							Image image = obj7.spot;
							if ((object)obj7.spot != null)
							{
								ownSprite = image.sprite;
								goto IL_06ab;
							}
						}
					}
				}
				goto IL_062f;
				IL_0501:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+30]");
				if ((UnityEngine.Object)0 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+30]");
					if ((nint)0 != 0)
					{
						_ = 0;
						Action action = () =>
						{
							if (_003C_003E8__1.spot != null && _003C_003E8__1.ownSprite != null)
							{
								_003C_003E8__1.spot.sprite = _003C_003E8__1.ownSprite;
							}
							WomenRoomGate womenRoomGate = _003C_003E8__1._003C_003E4__this;
							womenRoomGate._busy = false;
						};
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+30]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+30]");
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rdi_v1 (UnityEngine.Component)+30]");
								((DialogueManager)0).ShowDialogue(dialogue);
								goto IL_05d6;
							}
						}
					}
				}
				else
				{
					_003C_003Ec__DisplayClass22_0 obj8 = _003C_003E8__1;
					if (_003C_003E8__1 != null)
					{
						TurnAway(obj8.spot, obj8.ownSprite);
						_ = 0;
						goto IL_05d6;
					}
				}
				goto IL_062f;
				IL_05d6:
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
		private sealed class _003CWaitForMove_003Ed__20 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public WomenRoomGate _003C_003E4__this;

			private float _003Climit_003E5__2;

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
			public _003CWaitForMove_003Ed__20(int _003C_003E1__state)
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
				//IL_0210: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0088: Expected I4, but got I8
				//IL_0236: Expected I4, but got Obj
				//IL_0055: Expected I4, but got I8
				WomenRoomGate womenRoomGate = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_0040;
						}
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this != null)
						{
							goto IL_025f;
						}
					}
					else
					{
						_003C_003E1__state = -1;
						float time = Time.time;
						if ((object)_003C_003E4__this != null)
						{
							MapManager mapManager = womenRoomGate.mapManager;
							if ((object)womenRoomGate.mapManager != null)
							{
								float num = time + mapManager.moveDuration;
								float num2 = num + 1f;
								_003Climit_003E5__2 = num2;
								goto IL_025f;
							}
						}
					}
					goto IL_0228;
				}
				_003C_003E1__state = -1;
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
				IL_0228:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0040:
				return false;
				IL_025f:
				MapManager mapManager2 = womenRoomGate.mapManager;
				if ((object)womenRoomGate.mapManager != null)
				{
					if (mapManager2.blockingImage != null)
					{
						MapManager mapManager3 = womenRoomGate.mapManager;
						if ((object)womenRoomGate.mapManager == null || (object)mapManager3.blockingImage == null)
						{
							goto IL_0228;
						}
						if (mapManager3.blockingImage.activeSelf)
						{
							float time2 = Time.time;
							if (_003Climit_003E5__2 > time2)
							{
								_003C_003E2__current = null;
								_003C_003E1__state = 2;
								return true;
							}
						}
					}
					goto IL_0040;
				}
				goto IL_0228;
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

		public MapManager mapManager;

		public PlayerManager playerManager;

		public DialogueManager dialogueManager;

		[Header("Entering (the door's original action)")]
		public string mapName = "WL";

		public string playerKey = "WL12_1";

		[Header("Blocked")]
		[Tooltip("PlayerManager spot in front of the door")]
		public string doorSpotKey = "H3";

		public string dialogueBlocked = "Map/women_room_blocked";

		[Tooltip("Player picture while he stands at the door (looking up-right, at it). Empty: the 'back2' picture of another hall spot")]
		public Sprite facingDoorSprite;

		[Header("First try in business hours (once per save)")]
		public string dialogueBarge = "Map/women_room_barge";

		public string dialogueBargeAfter = "Map/women_room_barge_after";

		[Tooltip("Rest of that day")]
		public string dialogueBargeAgain = "Map/women_room_barge_again";

		[Tooltip("Women guests' SD picture under the women's changing room (MapManager.WLCanvasGroup)")]
		public string eventGuestsPath = "345/WL_EventGuests";

		[Tooltip("Hidden during that event (they stand where the guests are)")]
		public string[] eventHiddenPaths = new string[2] { "345/WIP_women_restroom", "345/WIP_women_shower" };

		private bool _busy;

		public static bool CanEnter
		{
			get
			{
				//IL_006e: Expected Obj, but got I4
				UnityEngine.Object instance = DataManager.instance;
				bool flag = DataManager.instance != null;
				if (!flag)
				{
					return flag;
				}
				DataManager instance2 = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					PlayerData nowPlayer = instance2.nowPlayer;
					if (instance2.nowPlayer != null)
					{
						object obj = nowPlayer._shopState - 2;
						return obj == null;
					}
				}
				throw new NullReferenceException();
			}
		}

		private void Awake()
		{
			Button component = GetComponent<Button>();
			UnityAction call = OnClicked;
			component.onClick.AddListener(call);
		}

		public void OnClicked()
		{
			if (_busy)
			{
				return;
			}
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				if (nowPlayer._shopState == 2)
				{
					if (mapManager != null)
					{
						mapManager.MoveTo(mapName);
					}
					if (playerManager != null)
					{
						string text = SpotKey();
						playerManager.ShowPlayer(text);
					}
					return;
				}
			}
			IEnumerator routine;
			MonoBehaviour monoBehaviour;
			string dialogue;
			if (DataManager.instance != null)
			{
				DataManager instance2 = DataManager.instance;
				PlayerData nowPlayer2 = instance2.nowPlayer;
				if (instance2.nowPlayer != null)
				{
					if (nowPlayer2.womenRoomBargedDay < 0 && mapManager != null && dialogueManager != null)
					{
						_003CBargeIn_003Ed__18 obj = new _003CBargeIn_003Ed__18(0);
						obj._003C_003E1__state = 0;
						obj._003C_003E4__this = this;
						obj.p = instance2.nowPlayer;
						routine = obj;
						monoBehaviour = mapManager;
						goto IL_02d3;
					}
					if (nowPlayer2.womenRoomBargedDay == nowPlayer2.daysSinceArinArrived)
					{
						dialogue = dialogueBargeAgain;
						goto IL_02e9;
					}
				}
			}
			dialogue = dialogueBlocked;
			goto IL_02e9;
			IL_02e9:
			IEnumerator enumerator = Blocked(dialogue);
			routine = enumerator;
			monoBehaviour = this;
			goto IL_02d3;
			IL_02d3:
			Coroutine coroutine = monoBehaviour.StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CBargeIn_003Ed__18))]
		private IEnumerator BargeIn(PlayerData p)
		{
			_003CBargeIn_003Ed__18 obj = new _003CBargeIn_003Ed__18(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.p = p;
			return obj;
		}

		private static Transform FindStandingCG()
		{
			//IL_0021: Expected Obj, but got I4
			//IL_002a: Expected Obj, but got I4
			//IL_012e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0133: Expected Obj, but got Unknown
			Transform[] array = UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
			object obj = 0;
			object obj2 = 0;
			while (true)
			{
				if ((nint)obj2 < array.Length)
				{
					if ((nint)obj >= array.Length)
					{
						break;
					}
					string text = array[obj].name;
					if (text == "StandingCG")
					{
						Transform parent = array[obj].parent;
						if (parent != null)
						{
							Transform parent2 = array[obj].parent;
							string text2 = parent2.name;
							if (!(text2 != "Dialogue"))
							{
								return array[obj];
							}
						}
					}
					obj++;
					obj2 = obj;
					continue;
				}
				return null;
			}
			return (Transform)(object)new IndexOutOfRangeException();
		}

		[IteratorStateMachine(typeof(_003CWaitForMove_003Ed__20))]
		private IEnumerator WaitForMove()
		{
			_003CWaitForMove_003Ed__20 obj = new _003CWaitForMove_003Ed__20(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private string SpotKey()
		{
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer == null || nowPlayer.shopLevel < 3 || playerKey == null || !playerKey.StartsWith("WL12_"))
					{
						goto IL_014c;
					}
					object obj = "WL12_";
					if ("WL12_" != null && playerKey != null)
					{
						string text = playerKey;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v224 @ rax_v17+10]");
						string text2 = text.Substring(0);
						return "WL345_" + text2;
					}
				}
				return (string)(object)new NullReferenceException();
			}
			goto IL_014c;
			IL_014c:
			return playerKey;
		}

		[IteratorStateMachine(typeof(_003CBlocked_003Ed__22))]
		private IEnumerator Blocked(string dialogue)
		{
			_003CBlocked_003Ed__22 obj = new _003CBlocked_003Ed__22(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.dialogue = dialogue;
			return obj;
		}

		private static void TurnAway(Image spot, Sprite ownSprite)
		{
			if (spot != null && ownSprite != null)
			{
				spot.sprite = ownSprite;
			}
		}

		private Image DoorSpotImage()
		{
			if (!string.IsNullOrEmpty(doorSpotKey))
			{
				Transform transform = base.transform;
				if ((object)transform != null)
				{
					Transform parent = transform.parent;
					if (!(parent != null))
					{
						goto IL_0130;
					}
					Transform transform2 = base.transform;
					if ((object)transform2 != null)
					{
						Transform parent2 = transform2.parent;
						string n = "Player_" + doorSpotKey;
						if ((object)parent2 != null)
						{
							Transform transform3 = parent2.Find(n);
							if (!(transform3 != null))
							{
								goto IL_0130;
							}
							if ((object)transform3 != null)
							{
								return transform3.GetComponent<Image>();
							}
						}
					}
				}
				return (Image)(object)new NullReferenceException();
			}
			goto IL_0130;
			IL_0130:
			return null;
		}

		private Sprite FacingDoorSprite()
		{
			//IL_00f3: Expected Obj, but got I4
			//IL_00fc: Expected Obj, but got I4
			//IL_01d4: Unknown result type (might be due to invalid IL or missing references)
			//IL_01d9: Expected Obj, but got Unknown
			if (facingDoorSprite == null)
			{
				Transform transform = base.transform;
				if ((object)transform != null)
				{
					Transform parent = transform.parent;
					if (!(parent != null))
					{
						return null;
					}
					Transform transform2 = base.transform;
					if ((object)transform2 != null)
					{
						Transform parent2 = transform2.parent;
						if ((object)parent2 != null)
						{
							Image[] componentsInChildren = parent2.GetComponentsInChildren<Image>(includeInactive: true);
							bool flag = componentsInChildren == null;
							object obj = 0;
							object obj2 = 0;
							if (!flag)
							{
								while (true)
								{
									if ((nint)obj2 < componentsInChildren.Length)
									{
										Image image = componentsInChildren[obj];
										if ((object)componentsInChildren[obj] == null)
										{
											break;
										}
										if (!(image.sprite != null))
										{
											goto IL_01cb;
										}
										if ((object)image.sprite == null)
										{
											break;
										}
										string text = image.sprite.name;
										if (text != "back2")
										{
											goto IL_01cb;
										}
										facingDoorSprite = image.sprite;
									}
									return facingDoorSprite;
									IL_01cb:
									obj++;
									obj2 = obj;
								}
							}
						}
					}
				}
				return (Sprite)(object)new NullReferenceException();
			}
			return facingDoorSprite;
		}
	}
}

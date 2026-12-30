using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;

namespace WRMY.Lobby
{
	public static class LaundryBasketTalk
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass6_0
		{
			public PlayerData p;

			internal void _003CRoutine_003Eb__0()
			{
				PlayerData playerData = p;
				if (!((List<object>)(object)playerData.seenTutorials).Contains((object)"laundry_towels_first"))
				{
					PlayerData playerData2 = p;
					playerData2.seenTutorials.Add("laundry_towels_first");
				}
			}
		}

		[CompilerGenerated]
		private sealed class _003CRoutine_003Ed__6 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerManager playerManager;

			public GameObject clicked;

			public DialogueManager dialogueManager;

			private _003C_003Ec__DisplayClass6_0 _003C_003E8__1;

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
			public _003CRoutine_003Ed__6(int _003C_003E1__state)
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
				//IL_00f4: Expected I4, but got I8
				//IL_0278: Expected VT, but got I4
				//IL_0601: Expected I4, but got Obj
				//IL_0451: Unknown result type (might be due to invalid IL or missing references)
				//IL_0456: Expected Obj, but got Unknown
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass6_0 obj = new _003C_003Ec__DisplayClass6_0();
					_003C_003E8__1 = obj;
					s_walking = true;
					string text = NearestSpot(playerManager, clicked);
					if (playerManager != null && text != null)
					{
						playerManager.ShowPlayer(text);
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
						goto IL_052d;
					}
					_003C_003E1__state = -1;
				}
				s_walking = false;
				DialogueManager dialogueManager4;
				string fileName;
				if (this.dialogueManager != null)
				{
					DialogueManager dialogueManager = this.dialogueManager;
					if (!dialogueManager.isDialogue)
					{
						_003C_003Ec__DisplayClass6_0 obj2 = _003C_003E8__1;
						RectTransform p;
						if (DataManager.instance != null)
						{
							DataManager instance = DataManager.instance;
							p = (RectTransform)(object)instance.nowPlayer;
						}
						else
						{
							p = null;
						}
						obj2.p = (PlayerData)(object)p;
						_003C_003Ec__DisplayClass6_0 obj3 = _003C_003E8__1;
						if (obj3.p != null)
						{
							PlayerData playerData = obj3.p;
							bool flag = playerData.seenTutorials == null;
							if (!flag)
							{
								bool flag2 = ((List<object>)(object)playerData.seenTutorials).Contains((object)"laundry_towels_first");
								if (!flag)
								{
									DialogueTrigger dialogueTrigger = UnityEngine.Object.FindFirstObjectByType<DialogueTrigger>();
									RectTransform[] array = UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
									bool flag3 = array == null;
									Scene scene = (Scene)0;
									RectTransform rectTransform = null;
									RectTransform rectTransform2 = null;
									if (!flag3)
									{
										GameObject arinSD = default;
										while (true)
										{
											RectTransform rectTransform3;
											if ((nint)rectTransform2 < array.Length)
											{
												rectTransform3 = array[(object)rectTransform];
												if ((object)array[(object)rectTransform] == null)
												{
													break;
												}
												string name = array[(object)rectTransform].name;
												if (!(name == "StandingCG"))
												{
													goto IL_0448;
												}
												Transform parent = array[(object)rectTransform].parent;
												if (!(parent != null))
												{
													goto IL_0448;
												}
												Transform parent2 = array[(object)rectTransform].parent;
												if ((object)parent2 == null)
												{
													break;
												}
												string name2 = parent2.name;
												if (!(name2 == "Dialogue"))
												{
													goto IL_0448;
												}
												GameObject gameObject = array[(object)rectTransform].gameObject;
												if ((object)gameObject == null)
												{
													break;
												}
												Scene scene2 = gameObject.scene;
												bool flag4 = scene.IsValid();
												scene = scene2;
												if (!flag4)
												{
													goto IL_0448;
												}
											}
											else
											{
												rectTransform3 = null;
											}
											DialogueManager dialogueManager2 = this.dialogueManager;
											bool flag5 = dialogueTrigger != null;
											bool flag6 = !flag5;
											Action<int> onDialogueLineStart = null;
											if (!flag6)
											{
												bool flag7 = rectTransform3 != null;
												bool flag8 = !flag7;
												onDialogueLineStart = null;
												if (!flag8)
												{
													Action<int> action = OpeningStageScript.Events("Lobby/laundry_towels_first", dialogueTrigger, rectTransform3, null, arinSD);
													onDialogueLineStart = action;
												}
											}
											dialogueManager2.OnDialogueLineStart = onDialogueLineStart;
											DialogueManager dialogueManager3 = this.dialogueManager;
											Action onDialogueEnd = () =>
											{
												PlayerData playerData2 = _003C_003E8__1.p;
												if (!((List<object>)(object)playerData2.seenTutorials).Contains((object)"laundry_towels_first"))
												{
													PlayerData playerData3 = _003C_003E8__1.p;
													playerData3.seenTutorials.Add("laundry_towels_first");
												}
											};
											dialogueManager3.OnDialogueEnd = onDialogueEnd;
											dialogueManager4 = this.dialogueManager;
											fileName = "Lobby/laundry_towels_first";
											goto IL_0637;
											IL_0448:
											rectTransform = (RectTransform)(rectTransform + 1);
											rectTransform2 = rectTransform;
										}
									}
									NullReferenceException ex = new NullReferenceException();
									return (byte)(int)ex != 0;
								}
							}
						}
						DialogueManager dialogueManager5 = this.dialogueManager;
						dialogueManager5.OnDialogueLineStart = null;
						DialogueManager dialogueManager6 = this.dialogueManager;
						dialogueManager6.OnDialogueEnd = null;
						dialogueManager4 = this.dialogueManager;
						fileName = "Lobby/laundry_towels";
						goto IL_0637;
					}
				}
				goto IL_052d;
				IL_0637:
				dialogueManager4.ShowDialogue(fileName);
				goto IL_052d;
				IL_052d:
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

		public const string Dialogue = "Lobby/laundry_towels";

		public const string FirstDialogue = "Lobby/laundry_towels_first";

		private const string FirstSeenKey = "laundry_towels_first";

		private static readonly string[] SpotKeys = new string[1] { "LD2" };

		private static bool s_walking;

		public static void Play(MonoBehaviour host)
		{
			if (!(host != null) || s_walking)
			{
				return;
			}
			DialogueManager dialogueManager = UnityEngine.Object.FindFirstObjectByType<DialogueManager>();
			bool flag = dialogueManager == null;
			if (!flag && dialogueManager.isDialogue == flag)
			{
				PlayerManager playerManager = UnityEngine.Object.FindFirstObjectByType<PlayerManager>();
				EventSystem current = EventSystem.current;
				GameObject clicked;
				if (current != null)
				{
					EventSystem current2 = EventSystem.current;
					clicked = current2.m_CurrentSelected;
				}
				else
				{
					clicked = null;
				}
				_003CRoutine_003Ed__6 obj = new _003CRoutine_003Ed__6(0);
				obj._003C_003E1__state = 0;
				obj.dialogueManager = dialogueManager;
				obj.playerManager = playerManager;
				obj.clicked = clicked;
				Coroutine coroutine = host.StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003CRoutine_003Ed__6))]
		private static IEnumerator Routine(DialogueManager dialogueManager, PlayerManager playerManager, GameObject clicked)
		{
			_003CRoutine_003Ed__6 obj = new _003CRoutine_003Ed__6(0);
			obj._003C_003E1__state = 0;
			obj.dialogueManager = dialogueManager;
			obj.playerManager = playerManager;
			obj.clicked = clicked;
			return obj;
		}

		private static Transform StandingCG()
		{
			//IL_0021: Expected VT, but got I4
			//IL_002a: Expected VT, but got I4
			//IL_0033: Expected VT, but got I4
			//IL_01e1: Invalid comparison between VT and I4
			//IL_0042: Invalid comparison between VT and I4
			//IL_0192: Unknown result type (might be due to invalid IL or missing references)
			//IL_0197: Expected VT, but got Unknown
			RectTransform[] array = UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
			Scene scene = (Scene)0;
			Scene scene2 = (Scene)0;
			Scene scene3 = (Scene)0;
			while (true)
			{
				if (scene3 < (object)array.Length)
				{
					if (scene >= (object)array.Length)
					{
						break;
					}
					string name = array[scene].name;
					if (name == "StandingCG")
					{
						Transform parent = array[scene].parent;
						if (parent != null)
						{
							Transform parent2 = array[scene].parent;
							string name2 = parent2.name;
							if (name2 == "Dialogue")
							{
								GameObject gameObject = array[scene].gameObject;
								Scene scene4 = gameObject.scene;
								bool flag = scene2.IsValid();
								scene2 = scene4;
								if (flag)
								{
									return array[scene];
								}
							}
						}
					}
					scene = (Scene)(scene + 1);
					scene3 = scene;
					continue;
				}
				return null;
			}
			return (Transform)(object)new IndexOutOfRangeException();
		}

		private unsafe static string NearestSpot(PlayerManager playerManager, GameObject clicked)
		{
			//IL_00b2: Expected Obj, but got I
			//IL_02ff: Expected Obj, but got I
			//IL_0272: Expected Obj, but got I
			//IL_0121: Expected Obj, but got I
			//IL_0166: Expected Obj, but got Ref
			//IL_024b: Expected Obj, but got I
			if (playerManager != null)
			{
				if ((object)playerManager == null)
				{
					return (string)(object)new NullReferenceException();
				}
				if (playerManager.lDPlayers != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					float num = 3.4028235E+38f;
					string result = null;
					List<object>.Enumerator enumerator = default;
					object obj = default;
					object obj2 = default;
					object obj4 = default;
					object obj5 = default;
					while (true)
					{
						if (enumerator.MoveNext())
						{
							if (obj == null)
							{
								continue;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v323 @ stack_-98+18]");
							if (!((UnityEngine.Object)0 != null))
							{
								continue;
							}
							string[] spotKeys = SpotKeys;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v323 @ stack_-98+10]");
							int num2 = Array.IndexOf<object>(spotKeys, 0);
							if (num2 >= 0)
							{
								if (!(clicked != null))
								{
									((List<MapPlayerData>.Enumerator*)(&enumerator))->Dispose();
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v323 @ stack_-98+10]");
									return (string)0;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v323 @ stack_-98+18]");
								if ((nint)0 == 0)
								{
									throw new NullReferenceException();
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v323 @ stack_-98+18]");
								Transform transform = ((Component)0).transform;
								if ((object)transform == null)
								{
									throw new NullReferenceException();
								}
								Vector3 position = transform.position;
								bool flag = (object)clicked == null;
								Component component = (Component)(&obj2);
								if (flag)
								{
									break;
								}
								Transform transform2 = clicked.transform;
								Vector3 position2 = transform2.position;
								float num3 = position.z - position2.z;
								object obj3 = obj4 - obj5;
								float num4 = position.x - position2.x;
								float num5 = num3 * num3;
								object obj6 = obj3 * obj3;
								float num6 = num4 * num4;
								float num7 = num6 + (float)obj6;
								float num8 = num7 + num5;
								if (num > num8)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v323 @ stack_-98+10]");
									result = (string)0;
									num = num8;
								}
							}
							continue;
						}
						((List<MapPlayerData>.Enumerator*)(&enumerator))->Dispose();
						return result;
					}
					throw new NullReferenceException();
				}
			}
			return null;
		}
	}
}

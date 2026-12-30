using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Reflection;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using WRMY.Lobby;

namespace LockerMiniGame
{
	[DefaultExecutionOrder(1000)]
	public class LockerLobbyReturn : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass13_0
		{
			public int picked;

			internal void _003CSkillOfferTalk_003Eb__0(int i)
			{
				picked = i;
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass14_0
		{
			public bool closed;

			internal void _003CTalk_003Eb__0()
			{
				closed = true;
			}
		}

		[CompilerGenerated]
		private sealed class _003CRoomDoneMonologue_003Ed__16 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerLobbyReturn _003C_003E4__this;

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
			public _003CRoomDoneMonologue_003Ed__16(int _003C_003E1__state)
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
				//IL_0097: Expected I4, but got I8
				//IL_0108: Expected I4, but got Obj
				LockerLobbyReturn lockerLobbyReturn = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(lockerLobbyReturn.roomDoneDelay);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_00fa;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null || (object)lockerLobbyReturn.dialogueManager == null)
					{
						goto IL_00fa;
					}
					lockerLobbyReturn.dialogueManager.ShowDialogue(lockerLobbyReturn.roomDoneDialogue);
				}
				return false;
				IL_00fa:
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
		private sealed class _003CSkillOfferTalk_003Ed__13 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerLobbyReturn _003C_003E4__this;

			private _003C_003Ec__DisplayClass13_0 _003C_003E8__1;

			private PlayerData _003Cp_003E5__2;

			private DialogueTrigger _003Ctrigger_003E5__3;

			private Transform _003CcgRoot_003E5__4;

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
			public _003CSkillOfferTalk_003Ed__13(int _003C_003E1__state)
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
				//IL_0012: Expected Obj, but got I8
				//IL_002c: Expected Obj, but got I8
				while (true)
				{
					int num = _003C_003E1__state;
					if (_003C_003E1__state > 5)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v60 @ rdx_v1+4B71F0+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v62 @ rcx_v3 (should have been resolved before IL gen)");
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

		[CompilerGenerated]
		private sealed class _003CTalk_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public string file;

			public LockerLobbyReturn _003C_003E4__this;

			public DialogueTrigger trigger;

			public Transform cgRoot;

			private _003C_003Ec__DisplayClass14_0 _003C_003E8__1;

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
			public _003CTalk_003Ed__14(int _003C_003E1__state)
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
				//IL_0212: Expected I4, but got I8
				//IL_0278: Expected I4, but got Obj
				LockerLobbyReturn lockerLobbyReturn = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003Ec__DisplayClass14_0 obj = new _003C_003Ec__DisplayClass14_0();
					_003C_003E8__1 = obj;
					if (!string.IsNullOrEmpty(file))
					{
						_003C_003Ec__DisplayClass14_0 obj2 = _003C_003E8__1;
						if (_003C_003E8__1 != null)
						{
							obj2.closed = false;
							if ((object)_003C_003E4__this != null)
							{
								DialogueManager dialogueManager = lockerLobbyReturn.dialogueManager;
								GameObject arinSD = default;
								Action<int> onDialogueLineStart = ((!(trigger != null) || !(cgRoot != null)) ? null : OpeningStageScript.Events(file, trigger, cgRoot, null, arinSD));
								if ((object)lockerLobbyReturn.dialogueManager != null)
								{
									dialogueManager.OnDialogueLineStart = onDialogueLineStart;
									DialogueManager dialogueManager2 = lockerLobbyReturn.dialogueManager;
									Action onDialogueEnd = () =>
									{
										_003C_003E8__1.closed = true;
									};
									if ((object)lockerLobbyReturn.dialogueManager != null)
									{
										dialogueManager2.OnDialogueEnd = onDialogueEnd;
										if ((object)lockerLobbyReturn.dialogueManager != null)
										{
											lockerLobbyReturn.dialogueManager.ShowDialogue(file);
											goto IL_02c6;
										}
									}
								}
							}
						}
						goto IL_026a;
					}
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					goto IL_02c6;
				}
				goto IL_025c;
				IL_026a:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_025c:
				return false;
				IL_02c6:
				_003C_003Ec__DisplayClass14_0 obj3 = _003C_003E8__1;
				if (_003C_003E8__1 != null)
				{
					if (!obj3.closed)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_025c;
				}
				goto IL_026a;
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

		public LockerCutscene cutscene;

		[Tooltip("Lobby dialogue window for the monologue after the changing room. Empty = none")]
		public DialogueManager dialogueManager;

		[Tooltip("Resources/Dialogue/... file shown when coming back from the changing room")]
		public string roomDoneDialogue;

		[Tooltip("Wait before that monologue (scene fade-in)")]
		public float roomDoneDelay;

		[Header("Maker's offer (skill LV.1 failed / quit, once per save: LockerSkill)")]
		[Tooltip("Resources/Dialogue/... before the choice")]
		public string skillBoostDialogue;

		[Tooltip("After 'Please' (LV.2)")]
		public string skillBoostYesDialogue;

		[Tooltip("After 'No need' (stays LV.1)")]
		public string skillBoostNoDialogue;

		[Tooltip("Row picture of the choice (Assets/Sprites/Lobby/dialogueOption.png, set by Tools > WRMY > Set Up Warumiyo Standing CG)")]
		public Sprite choiceRowSprite;

		[Tooltip("MapManager.MoveTo name of the men's locker room")]
		public string mapName;

		[Tooltip("PlayerManager key of the spot in front of the locker")]
		public string playerKey;

		private void Start()
		{
			//IL_0540: Expected Obj, but got I4
			//IL_054e: Expected I, but got Obj
			//IL_0566: Expected Obj, but got I4
			//IL_0574: Expected I, but got Obj
			//IL_0587: Expected Obj, but got I4
			//IL_0595: Expected I, but got Obj
			if (LockerFlow.Pending == LockerReturn.None)
			{
				return;
			}
			LockerFlow.Pending = LockerReturn.None;
			if (DataManager.instance != null)
			{
				if (LockerFlow.Pending != LockerReturn.Failed && LockerFlow.Pending != LockerReturn.Cleared)
				{
					goto IL_0158;
				}
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				nowPlayer.lockerResult = (int)LockerGameManager.LastResult;
				nowPlayer.lockerClearStage = LockerGameManager.LastClearStage;
			}
			if (LockerFlow.Pending == LockerReturn.Failed && DataManager.instance != null)
			{
				DataManager instance2 = DataManager.instance;
				PlayerData nowPlayer2 = instance2.nowPlayer;
				nowPlayer2.lockerRoomDoneDay = nowPlayer2.daysSinceArinArrived;
				if (ArinLobbyFlow.Instance != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDCE0");
					ArinLobbyFlow arinLobbyFlow = default;
					arinLobbyFlow.RefreshPlacement();
				}
			}
			goto IL_0158;
			IL_0158:
			if (this.mapManager == null)
			{
				MapManager mapManager = UnityEngine.Object.FindAnyObjectByType<MapManager>();
				this.mapManager = mapManager;
			}
			if (this.playerManager == null)
			{
				PlayerManager playerManager = UnityEngine.Object.FindAnyObjectByType<PlayerManager>();
				this.playerManager = playerManager;
			}
			if (this.mapManager != null)
			{
				SnapMap();
			}
			if (this.playerManager != null)
			{
				PlayerManager playerManager2 = this.playerManager;
				playerManager2.fadeDuration = 0f;
				this.playerManager.ShowPlayer(playerKey);
				PlayerManager playerManager3 = this.playerManager;
				playerManager3.fadeDuration = playerManager2.fadeDuration;
				SoundManager soundManager = UnityEngine.Object.FindAnyObjectByType<SoundManager>();
				if (soundManager != null && soundManager.SE != null)
				{
					soundManager.SE.Stop();
				}
			}
			LockerLobbyReturn lockerLobbyReturn;
			if (LockerFlow.Pending == LockerReturn.Cleared)
			{
				if (!(cutscene != null))
				{
					return;
				}
				GameObject gameObject = cutscene.gameObject;
				gameObject.SetActive(value: true);
				cutscene.StopAllCoroutines();
				object obj = 0;
				nint num = (nint)typeof(LockerCutscene._003CClearedRoutine_003Ed__45);
				lockerLobbyReturn = (LockerLobbyReturn)(object)cutscene;
			}
			else if (LockerFlow.Pending == LockerReturn.Done)
			{
				if (!(dialogueManager != null) || string.IsNullOrEmpty(roomDoneDialogue))
				{
					return;
				}
				object obj = 0;
				nint num = (nint)typeof(_003CRoomDoneMonologue_003Ed__16);
				lockerLobbyReturn = this;
			}
			else
			{
				if (LockerFlow.Pending != LockerReturn.Failed || !LockerSkill.OfferPending)
				{
					return;
				}
				LockerSkill.OfferPending = false;
				if (!(dialogueManager != null) || string.IsNullOrEmpty(skillBoostDialogue))
				{
					return;
				}
				object obj = 0;
				nint num = (nint)typeof(_003CSkillOfferTalk_003Ed__13);
				lockerLobbyReturn = this;
			}
			IEnumerator routine = null;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			_ = 0;
			Coroutine coroutine = lockerLobbyReturn.StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CSkillOfferTalk_003Ed__13))]
		private IEnumerator SkillOfferTalk()
		{
			_003CSkillOfferTalk_003Ed__13 obj = new _003CSkillOfferTalk_003Ed__13(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CTalk_003Ed__14))]
		private IEnumerator Talk(string file, DialogueTrigger trigger, Transform cgRoot)
		{
			_003CTalk_003Ed__14 obj = new _003CTalk_003Ed__14(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.file = file;
			obj.trigger = trigger;
			obj.cgRoot = cgRoot;
			return obj;
		}

		private Sprite RowSprite()
		{
			//IL_004a: Expected VT, but got Obj
			if (choiceRowSprite == null)
			{
				CharacterInteractionMenu characterInteractionMenu = UnityEngine.Object.FindAnyObjectByType<CharacterInteractionMenu>(FindObjectsInactive.Include);
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CharacterInteractionMenu));
				if ((object)typeFromHandle != null)
				{
					FieldInfo field = typeFromHandle.GetField("choiceRowSprite", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
					if (characterInteractionMenu != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1812BF240");
						object obj = default;
						if (obj != null)
						{
							if ((object)field == null)
							{
								goto IL_0160;
							}
							object value = field.GetValue(characterInteractionMenu);
							if (value != null)
							{
								bool flag = (object)value.GetType() != typeof(Sprite);
								Sprite result = null;
								if (!flag)
								{
									result = (Sprite)value;
								}
								return result;
							}
						}
					}
					return null;
				}
				goto IL_0160;
			}
			return choiceRowSprite;
			IL_0160:
			return (Sprite)(object)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CRoomDoneMonologue_003Ed__16))]
		private IEnumerator RoomDoneMonologue()
		{
			_003CRoomDoneMonologue_003Ed__16 obj = new _003CRoomDoneMonologue_003Ed__16(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private void SnapMap()
		{
			MapManager mapManager = this.mapManager;
			mapManager.moveDuration = 0f;
			mapManager.MoveTo(mapName);
			MapManager mapManager2 = this.mapManager;
			mapManager2.moveDuration = mapManager.moveDuration;
			if (mapManager2.lobbyCanvasGroup != null)
			{
				mapManager2.lobbyCanvasGroup.alpha = 0f;
				GameObject gameObject = mapManager2.lobbyCanvasGroup.gameObject;
				gameObject.SetActive(value: false);
			}
			MapManager mapManager3 = this.mapManager;
			if (mapManager3.iconCanvasGroup != null)
			{
				mapManager3.iconCanvasGroup.alpha = 0f;
				GameObject gameObject2 = mapManager3.iconCanvasGroup.gameObject;
				gameObject2.SetActive(value: false);
			}
			MapManager mapManager4 = this.mapManager;
			if (mapManager4.gaugeBarCanvasGroup != null)
			{
				mapManager4.gaugeBarCanvasGroup.alpha = 0f;
				GameObject gameObject3 = mapManager4.gaugeBarCanvasGroup.gameObject;
				gameObject3.SetActive(value: false);
			}
			MapManager mapManager5 = this.mapManager;
			if (mapManager5.MLCanvasGroup != null)
			{
				mapManager5.MLCanvasGroup.alpha = 1f;
				GameObject gameObject4 = mapManager5.MLCanvasGroup.gameObject;
				gameObject4.SetActive(value: true);
			}
		}

		private void SnapPlayer()
		{
			PlayerManager playerManager = this.playerManager;
			playerManager.fadeDuration = 0f;
			playerManager.ShowPlayer(playerKey);
			PlayerManager playerManager2 = this.playerManager;
			playerManager2.fadeDuration = playerManager.fadeDuration;
			SoundManager soundManager = UnityEngine.Object.FindAnyObjectByType<SoundManager>();
			if (soundManager != null && soundManager.SE != null)
			{
				soundManager.SE.Stop();
			}
		}

		private static void Show(CanvasGroup group, bool visible)
		{
			//IL_0051: Expected F4, but got I4
			if (group != null)
			{
				float alpha = ((!visible) ? 0f : 1f);
				group.alpha = alpha;
				GameObject gameObject = group.gameObject;
				gameObject.SetActive(visible);
			}
		}

		public LockerLobbyReturn()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C9D]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			roomDoneDialogue = "Locker/room_done";
			roomDoneDelay = 0.6f;
			skillBoostDialogue = "Locker/skill_boost";
			skillBoostYesDialogue = "Locker/skill_boost_yes";
			skillBoostNoDialogue = "Locker/skill_boost_no";
			mapName = "ml";
			playerKey = "ML345_2";
		}
	}
}

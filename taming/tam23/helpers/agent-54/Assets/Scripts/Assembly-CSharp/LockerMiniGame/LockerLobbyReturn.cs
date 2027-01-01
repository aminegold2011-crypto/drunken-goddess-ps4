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
			private int _003C_003E1__state;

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
				throw new NullReferenceException();
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				NotSupportedException ex = new NotSupportedException();
				throw ex;
			}
		}

		[CompilerGenerated]
		private sealed class _003CSkillOfferTalk_003Ed__13 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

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
				// HYPOTHESIS / IL-LOSS BLOCKER: Cpp2IL could not resolve the iterator
				// switch dispatch (unmanaged jump-table load @4B71F0 and `Indirect jump:
				// v62`); only the `state > 5` bound survived. The lifted body looped back
				// to the destroyed jump and would spin forever. The six state bodies
				// cannot be recovered from the available Assembly-CSharp IL, so this
				// method fails closed (completes) instead of hanging the Unity main thread.
				if (_003C_003E1__state > 5)
				{
					return false;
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
				NotSupportedException ex = new NotSupportedException();
				throw ex;
			}
		}

		[CompilerGenerated]
		private sealed class _003CTalk_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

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
								// HYPOTHESIS (Cpp2IL uninit-read local): Talk d__14.MoveNext local 4
								// (GameObject) is read at IL_0126 with no store in the lifted IL; the
								// fifth OpeningStageScript.Events argument is restored as null.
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
				throw new NullReferenceException();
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
				NotSupportedException ex = new NotSupportedException();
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
			if (LockerFlow.Pending == LockerReturn.None)
			{
				return;
			}
			// HYPOTHESIS (Cpp2IL saved-local loss): the lifted IL clears
			// LockerFlow.Pending to None at IL_0005 (RVA 0x1388fc) and then
			// re-reads the static at IL_003c / IL_005a / IL_04e1 / IL_0318 /
			// IL_039e / IL_040f. Taken literally every return branch below is
			// dead, so the game would never record the locker result, run the
			// cleared cutscene, show the room-done monologue or offer the
			// maker's skill boost. Cpp2IL re-materialises the pre-clear
			// register value as a fresh ldsfld at each use; the original
			// capture of Pending before the clear is restored here.
			LockerReturn pending = LockerFlow.Pending;
			LockerFlow.Pending = LockerReturn.None;
			if (DataManager.instance != null)
			{
				if (pending != LockerReturn.Failed && pending != LockerReturn.Cleared)
				{
					goto IL_0158;
				}
				DataManager instance = DataManager.instance;
				PlayerData nowPlayer = instance.nowPlayer;
				nowPlayer.lockerResult = (int)LockerGameManager.LastResult;
				nowPlayer.lockerClearStage = LockerGameManager.LastClearStage;
			}
			if (pending == LockerReturn.Failed && DataManager.instance != null)
			{
				DataManager instance2 = DataManager.instance;
				PlayerData nowPlayer2 = instance2.nowPlayer;
				nowPlayer2.lockerRoomDoneDay = nowPlayer2.daysSinceArinArrived;
				if (ArinLobbyFlow.Instance != null)
				{
					// HYPOTHESIS: IL call @1803EDCE0 (lost) sits between the Instance
					// null check and RefreshPlacement; invoke it on the singleton.
					ArinLobbyFlow.Instance.RefreshPlacement();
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
				// HYPOTHESIS (Cpp2IL saved-local loss): IL_0255-IL_0295 zeroes
				// fadeDuration for the snap, then restores it by re-loading the
				// already-zeroed field (ldloc 20; ldfld fadeDuration). The
				// original saved the duration before zeroing it; otherwise every
				// later fade in the game would have duration 0.
				float fadeDuration = playerManager2.fadeDuration;
				playerManager2.fadeDuration = 0f;
				this.playerManager.ShowPlayer(playerKey);
				PlayerManager playerManager3 = this.playerManager;
				playerManager3.fadeDuration = fadeDuration;
				SoundManager soundManager = UnityEngine.Object.FindAnyObjectByType<SoundManager>();
				if (soundManager != null && soundManager.SE != null)
				{
					soundManager.SE.Stop();
				}
			}
			// tam23 helper agent-54: RVA 0x1390a4 IL_0318-05ba. Cpp2IL lost the routine
			// construction call @1803F2F90 (ldtoken + InterfaceDispatcher) and emitted
			// (LockerLobbyReturn)(object)cutscene. HYPOTHESIS: each branch starts the
			// state machine whose type token the IL carries: Cleared ->
			// LockerCutscene.PlayClearedSequence (same SetActive/StopAllCoroutines/
			// StartCoroutine(ClearedRoutine) sequence as the IL inline copy,
			// LockerCutscene.cs:925), Done -> RoomDoneMonologue(), Failed ->
			// SkillOfferTalk(). loc49 is cutscene for Cleared and `this` otherwise,
			// and IL_04a8 calls MonoBehaviour::StartCoroutine on loc49.
			if (pending == LockerReturn.Cleared)
			{
				if (!(cutscene != null))
				{
					return;
				}
				cutscene.PlayClearedSequence();
			}
			else if (pending == LockerReturn.Done)
			{
				if (!(dialogueManager != null) || string.IsNullOrEmpty(roomDoneDialogue))
				{
					return;
				}
				StartCoroutine(RoomDoneMonologue());
			}
			else
			{
				if (pending != LockerReturn.Failed || !LockerSkill.OfferPending)
				{
					return;
				}
				LockerSkill.OfferPending = false;
				if (!(dialogueManager != null) || string.IsNullOrEmpty(skillBoostDialogue))
				{
					return;
				}
				StartCoroutine(SkillOfferTalk());
			}
		}

		[IteratorStateMachine(typeof(_003CSkillOfferTalk_003Ed__13))]
		private IEnumerator SkillOfferTalk()
		{
			_003CSkillOfferTalk_003Ed__13 obj = new _003CSkillOfferTalk_003Ed__13(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CTalk_003Ed__14))]
		private IEnumerator Talk(string file, DialogueTrigger trigger, Transform cgRoot)
		{
			_003CTalk_003Ed__14 obj = new _003CTalk_003Ed__14(0);
			obj._003C_003E4__this = this;
			obj.file = file;
			obj.trigger = trigger;
			obj.cgRoot = cgRoot;
			return obj;
		}

		private Sprite RowSprite()
		{
			// tam23 helper agent-54: RVA 0x138f88 IL. Verified against raw IL:
			// IL_003b-004a emits Type.GetTypeFromHandle twice; IL_006b calls
			// Type.GetField("choiceRowSprite", BindingFlags 52); IL_00a9 is the
			// unresolved call @1812BF240 whose object result (loc9) is null-checked
			// at IL_00b3-00c6 (return null when null). IL_00d0-00e3 throws
			// NullReferenceException when field == null (IL_0160 newobj NRE; ret);
			// IL_00ed-0177 reads field.GetValue(menu), returns null unless the
			// value is a Sprite, and otherwise returns it. If menu/field yield
			// nothing the IL returns null (IL_0157), which is also the fall-through
			// value of choiceRowSprite here because choiceRowSprite was null.
			// HYPOTHESIS: @1812BF240 itself cannot be resolved from the recovered
			// IL; the override keeps the observable reflection contract and its
			// null/type guards without inventing that call.
			if (choiceRowSprite == null)
			{
				CharacterInteractionMenu characterInteractionMenu = UnityEngine.Object.FindAnyObjectByType<CharacterInteractionMenu>(FindObjectsInactive.Include);
				Type type = typeof(CharacterInteractionMenu);
				if (type == null)
				{
					throw new NullReferenceException();
				}
				FieldInfo field = type.GetField("choiceRowSprite", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
				if (characterInteractionMenu != null)
				{
					if (field == null)
					{
						throw new NullReferenceException();
					}
					object value = field.GetValue(characterInteractionMenu);
					if (value != null && value.GetType() == typeof(Sprite))
					{
						return (Sprite)value;
					}
				}
			}
			return choiceRowSprite;
		}

		[IteratorStateMachine(typeof(_003CRoomDoneMonologue_003Ed__16))]
		private IEnumerator RoomDoneMonologue()
		{
			_003CRoomDoneMonologue_003Ed__16 obj = new _003CRoomDoneMonologue_003Ed__16(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		private void SnapMap()
		{
			MapManager mapManager = this.mapManager;
			// HYPOTHESIS (Cpp2IL saved-local loss): raw IL RVA 0x139150 zeroes
			// moveDuration (IL_0018), calls MoveTo, then restores it from the
			// zeroed field (ldloc 0; ldfld moveDuration at IL_0043). The
			// original saved the configured duration before the snap.
			float moveDuration = mapManager.moveDuration;
			mapManager.moveDuration = 0f;
			mapManager.MoveTo(mapName);
			MapManager mapManager2 = this.mapManager;
			mapManager2.moveDuration = moveDuration;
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
			// HYPOTHESIS (Cpp2IL saved-local loss): same pattern as Start/SnapMap
			// (raw IL RVA 0x139378 IL_000e-IL_003e).
			float fadeDuration = playerManager.fadeDuration;
			playerManager.fadeDuration = 0f;
			playerManager.ShowPlayer(playerKey);
			PlayerManager playerManager2 = this.playerManager;
			playerManager2.fadeDuration = fadeDuration;
			SoundManager soundManager = UnityEngine.Object.FindAnyObjectByType<SoundManager>();
			if (soundManager != null && soundManager.SE != null)
			{
				soundManager.SE.Stop();
			}
		}

		private static void Show(CanvasGroup group, bool visible)
		{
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

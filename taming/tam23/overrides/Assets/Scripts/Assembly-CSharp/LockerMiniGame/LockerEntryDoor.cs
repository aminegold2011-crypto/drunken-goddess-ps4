using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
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
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				int state = _003C_003E1__state;
				if (state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E4__this._busy = true;
					PlayerManager playerManager = UnityEngine.Object.FindAnyObjectByType<PlayerManager>();
					if (playerManager != null)
					{
						_003C_003E2__current = playerManager.WaitUntilArrived();
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if (state != 1)
				{
					return false;
				}
				_003C_003E1__state = -1;
				LockerEntryDoor self = _003C_003E4__this;
				if (self.dialogueManager == null || DataManager.instance == null)
				{
					self._busy = false;
					self.OpenLocker();
					return false;
				}
				PlayerData nowPlayer = DataManager.instance.nowPlayer;
				string file;
				Action after = null;
				if (nowPlayer.lockerFoundDay < 0)
				{
					file = self.dialogueFound;
				}
				else if (nowPlayer.lockerFoundDay >= nowPlayer.daysSinceArinArrived)
				{
					file = self.dialogueSameDay;
				}
				else if (nowPlayer.shopState == 1)
				{
					file = self.dialogueLateGuests;
				}
				else if (nowPlayer.lockerPlayedDay == nowPlayer.daysSinceArinArrived)
				{
					file = self.dialogueDoneToday;
				}
				else if (nowPlayer.shopState != 0)
				{
					file = self.dialogueDoneToday;
				}
				else if (nowPlayer.receptionPlayedToday)
				{
					file = self.dialogueDoneToday;
				}
				else if (ArinLobbyFlow.IsCalledToday)
				{
					file = ((nowPlayer.lockerPlayCount != 0) ? self.dialogueStart : self.dialogueStartFirst);
					if (nowPlayer.currentDay % 4 == 1)
					{
						after = delegate
						{
							self._busy = true;
							self.Talk(self.dialogueAloneToday, self.OpenLocker);
						};
					}
					else
					{
						after = self.OpenLocker;
					}
				}
				else
				{
					file = self.dialogueLobbyWait;
				}
				self.Talk(file, after);
				return false;
			}

			bool IEnumerator.MoveNext()
			{
				return MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				throw new NotSupportedException();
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
			component.onClick.AddListener(Enter);
		}

		public void Enter()
		{
			if (_busy)
			{
				return;
			}
			if (cutscene != null && cutscene.IsOpen)
			{
				return;
			}
			StartCoroutine(EnterRoutine());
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
			dialogueManager.OnDialogueLineStart = null;
			dialogueManager.OnDialogueEnd = delegate
			{
				_busy = false;
				if (after != null)
				{
					after();
				}
			};
			dialogueManager.ShowDialogue(file);
		}

		private void OpenLocker()
		{
			if (cutscene == null)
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
			cutscene.Open();
		}

		public LockerEntryDoor()
		{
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

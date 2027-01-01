using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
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
				_003C_003E4__this._busy = false;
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
				_003C_003E4__this._busy = false;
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

			private bool MoveNext()
			{
				int num = _003C_003E1__state;
				if (num == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E8__1 = new _003C_003Ec__DisplayClass18_0();
					// HYPOTHESIS (recovered IL loss at 0x0945-0x0956): the display-class address is computed
					// and the store is missing, but _003CBargeIn_003Eb__1 dereferences _003C_003E4__this, so the
					// initializer assigned it here.
					_003C_003E8__1._003C_003E4__this = _003C_003E4__this;
					_003C_003E4__this._busy = true;
					// HYPOTHESIS (recovered IL loss at 0x09b0): the load of PlayerData.daysSinceArinArrived
					// ([p+0x24]) is present but its destination store is missing. womenRoomBargedDay is only
					// read elsewhere (OnClicked) and initialized to -1, so the original statement was:
					p.womenRoomBargedDay = p.daysSinceArinArrived;
					if (_003C_003E4__this.mapManager.WLCanvasGroup != null)
					{
						_003Cguests_003E5__2 = _003C_003E4__this.mapManager.WLCanvasGroup.transform.Find(_003C_003E4__this.eventGuestsPath);
					}
					if (_003Cguests_003E5__2 != null)
					{
						_003Cguests_003E5__2.gameObject.SetActive(true);
					}
					_003Chidden_003E5__3 = new List<GameObject>();
					if (_003C_003E4__this.mapManager.WLCanvasGroup != null && _003C_003E4__this.eventHiddenPaths != null)
					{
						string[] eventHiddenPaths = _003C_003E4__this.eventHiddenPaths;
						for (int i = 0; i < eventHiddenPaths.Length; i++)
						{
							Transform transform = _003C_003E4__this.mapManager.WLCanvasGroup.transform.Find(eventHiddenPaths[i]);
							if (transform != null && transform.gameObject.activeSelf)
							{
								transform.gameObject.SetActive(false);
								_003Chidden_003E5__3.Add(transform.gameObject);
							}
						}
					}
					if (ArinLobbyFlow.Instance != null)
					{
						ArinLobbyFlow.Instance.RefreshPlacement();
					}
					_003C_003E4__this.mapManager.MoveTo(_003C_003E4__this.mapName);
					if (_003C_003E4__this.playerManager != null)
					{
						_003C_003E4__this.playerManager.ShowPlayer(_003C_003E4__this.SpotKey());
					}
					_003C_003E2__current = _003C_003E4__this.WaitForMove();
					_003C_003E1__state = 1;
					return true;
				}
				if (num == 3)
				{
					_003C_003E1__state = -1;
					MapClickGuard.Hold(0.3f);
					if (_003Cguests_003E5__2 != null)
					{
						_003Cguests_003E5__2.gameObject.SetActive(false);
					}
					foreach (GameObject item in _003Chidden_003E5__3)
					{
						item.SetActive(true);
					}
					DialogueManager dialogueManager = _003C_003E4__this.dialogueManager;
					// The dialogue-end handler (<BargeIn>b__1) clears _busy once the "after" dialogue finishes.
					dialogueManager.OnDialogueEnd = _003C_003E8__1._003CBargeIn_003Eb__1;
					dialogueManager.ShowDialogue(_003C_003E4__this.dialogueBargeAfter);
					return false;
				}
				if (num != 1 && num != 2)
				{
					return false;
				}
				if (num == 1)
				{
					_003C_003E1__state = -1;
					MapClickGuard.Hold(0.3f);
					_003C_003E8__1.closed = false;
					DialogueTrigger dialogueTrigger = UnityEngine.Object.FindAnyObjectByType<DialogueTrigger>();
					// The recovered IL inlined the body of FindStandingCG() here (a static member of this class);
					// calling it directly reproduces the same scan.
					Transform standingCG = FindStandingCG();
					if (dialogueTrigger == null || standingCG == null)
					{
						Debug.LogWarning("[Women's Room Event] No " + ((dialogueTrigger != null) ? "Canvas/Dialogue/StandingCG" : "DialogueTrigger") + ": the shake effects are skipped.");
					}
					Action<int> action = null;
					if (dialogueTrigger != null && standingCG != null)
					{
						action = OpeningStageScript.Events(_003C_003E4__this.dialogueBarge, dialogueTrigger, standingCG, null, null);
					}
					Debug.Log("[Women's Room Event] Barge-in: " + ((action != null) ? "screen / box shake on" : ("NO stage events (" + _003C_003E4__this.dialogueBarge + "_stage.csv not loaded)")));
					DialogueManager dialogueManager2 = _003C_003E4__this.dialogueManager;
					dialogueManager2.OnDialogueEnd = _003C_003E8__1._003CBargeIn_003Eb__0;
					dialogueManager2.ShowDialogue(_003C_003E4__this.dialogueBarge);
				}
				else
				{
					_003C_003E1__state = -1;
				}
				while (!_003C_003E8__1.closed)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				}
				_003C_003E4__this.mapManager.MoveTo("hall");
				if (_003C_003E4__this.playerManager != null && !string.IsNullOrEmpty(_003C_003E4__this.doorSpotKey))
				{
					_003C_003E4__this.playerManager.ShowPlayer(_003C_003E4__this.doorSpotKey);
				}
				_003C_003E2__current = _003C_003E4__this.WaitForMove();
				_003C_003E1__state = 3;
				return true;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				throw new NotSupportedException();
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
				int num = _003C_003E1__state;
				if (num == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E8__1 = new _003C_003Ec__DisplayClass22_0();
					_003C_003E8__1._003C_003E4__this = _003C_003E4__this;
					_003C_003E8__1.spot = _003C_003E4__this.DoorSpotImage();
					_003C_003E8__1.ownSprite = ((_003C_003E8__1.spot != null) ? _003C_003E8__1.spot.sprite : null);
					Sprite sprite = _003C_003E4__this.FacingDoorSprite();
					if (_003C_003E8__1.spot != null && sprite != null)
					{
						_003C_003E8__1.spot.sprite = sprite;
					}
					if (_003C_003E4__this.playerManager != null && !string.IsNullOrEmpty(_003C_003E4__this.doorSpotKey))
					{
						_003C_003E4__this.playerManager.ShowPlayer(_003C_003E4__this.doorSpotKey);
					}
					if (_003C_003E4__this.playerManager != null)
					{
						_003C_003E2__current = _003C_003E4__this.playerManager.WaitUntilArrived();
						_003C_003E1__state = 1;
						return true;
					}
				}
				else
				{
					if (num != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
				}
				if (_003C_003E4__this.dialogueManager != null)
				{
					// HYPOTHESIS (recovered IL loss at 0x0594): the Action created from <Blocked>b__0 is
					// loaded and immediately popped instead of stored into DialogueManager.OnDialogueEnd.
					// The callback restores the spot sprite and clears _busy, and is the only reason the
					// display class exists, so the assignment is restored here.
					_003C_003E4__this.dialogueManager.OnDialogueEnd = _003C_003E8__1._003CBlocked_003Eb__0;
					_003C_003E4__this.dialogueManager.ShowDialogue(dialogue);
				}
				else
				{
					TurnAway(_003C_003E8__1.spot, _003C_003E8__1.ownSprite);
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
				throw new NotSupportedException();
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
				int num = _003C_003E1__state;
				if (num == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (num == 1)
				{
					_003C_003E1__state = -1;
					_003Climit_003E5__2 = Time.time + _003C_003E4__this.mapManager.moveDuration + 1f;
				}
				else if (num != 2)
				{
					return false;
				}
				else
				{
					_003C_003E1__state = -1;
				}
				while (_003C_003E4__this.mapManager.blockingImage != null && _003C_003E4__this.mapManager.blockingImage.activeSelf && Time.time < _003Climit_003E5__2)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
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
				throw new NotSupportedException();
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
				if (DataManager.instance == null)
				{
					return false;
				}
				return DataManager.instance.nowPlayer._shopState == 2;
			}
		}

		private void Awake()
		{
			GetComponent<Button>().onClick.AddListener(OnClicked);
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
			string dialogue;
			if (DataManager.instance != null)
			{
				DataManager instance2 = DataManager.instance;
				PlayerData nowPlayer2 = instance2.nowPlayer;
				if (nowPlayer2 != null)
				{
					if (nowPlayer2.womenRoomBargedDay < 0 && mapManager != null && dialogueManager != null)
					{
						_003CBargeIn_003Ed__18 obj = new _003CBargeIn_003Ed__18(0);
						obj._003C_003E1__state = 0;
						obj._003C_003E4__this = this;
						obj.p = instance2.nowPlayer;
						mapManager.StartCoroutine(obj);
						return;
					}
					if (nowPlayer2.womenRoomBargedDay == nowPlayer2.daysSinceArinArrived)
					{
						dialogue = dialogueBargeAgain;
						goto ShowBlocked;
					}
				}
			}
			dialogue = dialogueBlocked;
			ShowBlocked:
			StartCoroutine(Blocked(dialogue));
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
			Transform[] array = UnityEngine.Object.FindObjectsByType<Transform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
			for (int i = 0; i < array.Length; i++)
			{
				if (array[i].name == "StandingCG")
				{
					Transform parent = array[i].parent;
					if (parent != null && parent.name == "Dialogue")
					{
						return array[i];
					}
				}
			}
			return null;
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
				PlayerData nowPlayer = DataManager.instance.nowPlayer;
				if (nowPlayer != null && nowPlayer.shopLevel >= 3 && playerKey != null && playerKey.StartsWith("WL12_"))
				{
					return "WL345_" + playerKey.Substring("WL12_".Length);
				}
			}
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
			if (string.IsNullOrEmpty(doorSpotKey))
			{
				return null;
			}
			Transform parent = base.transform.parent;
			if (parent != null)
			{
				Transform transform = parent.Find("Player_" + doorSpotKey);
				if (transform != null)
				{
					return transform.GetComponent<Image>();
				}
			}
			return null;
		}

		private Sprite FacingDoorSprite()
		{
			if (facingDoorSprite == null)
			{
				Transform parent = base.transform.parent;
				if (parent == null)
				{
					return null;
				}
				Image[] componentsInChildren = parent.GetComponentsInChildren<Image>(includeInactive: true);
				for (int i = 0; i < componentsInChildren.Length; i++)
				{
					if (componentsInChildren[i].sprite != null && componentsInChildren[i].sprite.name == "back2")
					{
						facingDoorSprite = componentsInChildren[i].sprite;
						return facingDoorSprite;
					}
				}
			}
			return facingDoorSprite;
		}
	}
}

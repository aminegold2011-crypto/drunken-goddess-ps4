// tam13 helper override (agent-56). Reconstructed from the recovered Assembly-CSharp IL
// (recovered Assembly-CSharp.dll sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9,
// lifted IL via ilspycmd 11.3.0.10298) and raw388/LockerMiniGame/LobbyLockerDoors.cs.
// Method RVAs: Start 0x135f48, IsInUseToday 0x1362ec, IsInUse 0x136594, InUseNow 0x136678,
// OnClicked 0x13687c, GuestAtLocker 0x1369e4, LateUpdate 0x136b78, ClickRoutine 0x136d60,
// PlaySe 0x136db0, Roll 0x136e10, .ctor 0x136f24; nested MoveNext 0x21093c,
// lambdas <Start>b__0 0x210718 and <IsInUse>b__0 0x2108c8.
// IL accesses Button::m_OnClick, DialogueManager::isDialogue and PlayerData::_shopState
// directly; the clean override uses their public equivalents onClick, IsOpen and shopState
// (same UnityEvent instance / backing fields).
// HYPOTHESIS: Roll's tail after the FNV-1a loop (constant 2166136261, prime 16777619) was
// lifted only as a cvtsi2sd conversion plus a float multiply by 2^-24 (5.9604645E-08f);
// restored as (hash & 0xFFFFFF) / 16777216f to map the low 24 bits into [0,1). Low 24 bits
// are identical whether the accumulator is 32-bit or 64-bit.
// HYPOTHESIS: Start's day test is lifted from currentDay & 0x80000003 with the native
// signed-modulo fixup and a ==1 comparison; restored as normalized currentDay % 4 == 1.
// HYPOTHESIS: the IsInUse predicate lost the d.id load (unmanaged memory load marker at
// Door+0x10) and returns d; restored as d != null && d.id == id (the List.FindIndex match).
// HYPOTHESIS: Start's `_inUse[i] = IsInUseToday(door, day, aloneDay)` element store is
// missing from the lifted IL (the _inUse array load, the call and its result survive, then
// the result is popped); restored as the direct assignment.
using System;
using System.Collections;
using System.Collections.Generic;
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
			int day = 0;
			bool aloneDay = false;
			if (DataManager.instance != null)
			{
				DataManager dataManager = DataManager.instance;
				PlayerData nowPlayer = dataManager.nowPlayer;
				if (dataManager.nowPlayer != null)
				{
					day = nowPlayer.daysSinceArinArrived;
					int num = nowPlayer.currentDay % 4;
					if (num < 0)
					{
						num += 4;
					}
					aloneDay = num == 1;
				}
			}
			List<Door> list = doors;
			_inUse = new bool[list.Count];
			_open = new bool[list.Count];
			_busy = new bool[list.Count];
			if (list.Count <= 0)
			{
				return;
			}
			for (int i = 0; i < list.Count; i++)
			{
				Door door = doors[i];
				if (door == null)
				{
					continue;
				}
				_inUse[i] = IsInUseToday(door, day, aloneDay);
				if (door.image != null && door.closedSprite != null)
				{
					door.image.sprite = door.closedSprite;
				}
				if (door.button != null)
				{
					int index = i;
					door.button.onClick.AddListener(delegate
					{
						if (_busy[index])
						{
							return;
						}
						if (!GuestAtLocker(index))
						{
							StartCoroutine(ClickRoutine(index));
						}
						else if (dialogueManager != null && !dialogueManager.IsOpen && !string.IsNullOrEmpty(lateGuestDialogue))
						{
							dialogueManager.OnDialogueLineStart = null;
							dialogueManager.ShowDialogue(lateGuestDialogue);
						}
					});
				}
			}
		}

		private bool IsInUseToday(Door d, int day, bool aloneDay)
		{
			if (d.openSprite == null || d.id == arinLockerId)
			{
				return true;
			}
			bool flag = !string.IsNullOrEmpty(womenPrefix) && d.id != null && d.id.StartsWith(womenPrefix, StringComparison.Ordinal);
			if (flag && aloneDay)
			{
				return false;
			}
			return inUseChance > Roll(day, d.id);
		}

		public bool IsInUse(string id)
		{
			int num = doors.FindIndex((Door d) => d != null && d.id == id);
			if (num < 0)
			{
				return false;
			}
			return InUseNow(num);
		}

		private bool InUseNow(int i)
		{
			if (_inUse == null)
			{
				return false;
			}
			if (!_inUse[i])
			{
				return false;
			}
			if (doors[i] == null || doors[i].openSprite == null)
			{
				return true;
			}
			if (DataManager.instance == null || DataManager.instance.nowPlayer == null)
			{
				return true;
			}
			return DataManager.instance.nowPlayer.shopState != 2;
		}

		private void OnClicked(int i)
		{
			if (_busy[i])
			{
				return;
			}
			if (!GuestAtLocker(i))
			{
				StartCoroutine(ClickRoutine(i));
			}
			else if (dialogueManager != null && !dialogueManager.IsOpen && !string.IsNullOrEmpty(lateGuestDialogue))
			{
				dialogueManager.OnDialogueLineStart = null;
				dialogueManager.ShowDialogue(lateGuestDialogue);
			}
		}

		private bool GuestAtLocker(int i)
		{
			if (DataManager.instance != null)
			{
				DataManager dataManager = DataManager.instance;
				PlayerData nowPlayer = dataManager.nowPlayer;
				if (dataManager.nowPlayer != null && nowPlayer.shopState == 1)
				{
					return doors[i] != null && doors[i].id == lateGuestLockerId;
				}
			}
			return false;
		}

		private void LateUpdate()
		{
			if (_inUse == null)
			{
				return;
			}
			for (int i = 0; i < doors.Count; i++)
			{
				Door door = doors[i];
				if (door == null)
				{
					continue;
				}
				if (door.button != null && door.id == lateGuestLockerId)
				{
					UnityEventCallState state = GuestAtLocker(i) ? UnityEventCallState.Off : UnityEventCallState.RuntimeOnly;
					for (int j = 0; j < door.button.onClick.GetPersistentEventCount(); j++)
					{
						door.button.onClick.SetPersistentListenerState(j, state);
					}
				}
			}
		}

		private IEnumerator ClickRoutine(int i)
		{
			_busy[i] = true;
			PlayerManager playerManager = UnityEngine.Object.FindAnyObjectByType<PlayerManager>();
			if (playerManager != null)
			{
				yield return playerManager.WaitUntilArrived();
			}
			Door door = doors[i];
			if (!InUseNow(i))
			{
				_open[i] = !_open[i];
				if (door.image != null)
				{
					door.image.sprite = _open[i] ? door.openSprite : door.closedSprite;
				}
				if (door.wood)
				{
					PlaySe(woodOpenSe);
				}
				else
				{
					PlaySe(metalOpenSe);
				}
			}
			else
			{
				PlaySe(door.wood ? woodLockedSe : metalLockedSe);
				if (dialogueManager != null && !string.IsNullOrEmpty(lockedDialogue))
				{
					dialogueManager.ShowDialogue(lockedDialogue);
				}
			}
			_busy[i] = false;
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
			string text = day.ToString();
			string text2 = id + "#" + text;
			int hash = unchecked((int)2166136261u);
			for (int i = 0; i < text2.Length; i++)
			{
				hash = unchecked((hash ^ text2[i]) * 16777619);
			}
			return (hash & 0xFFFFFF) / 16777216f;
		}

		public LobbyLockerDoors()
		{
			doors = new List<Door>();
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

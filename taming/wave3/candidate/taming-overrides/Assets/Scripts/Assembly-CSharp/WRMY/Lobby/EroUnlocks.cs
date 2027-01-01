using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp.dll
	// (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation):
	//   MassageWatcher.Update 0x2296e8, EroUnlocks.get_Player 0x1678a4,
	//   add/remove_Changed 0x16768c/0x167798, IsUnlocked 0x167930,
	//   IsUnlockedInSave 0x167a10, Unlock 0x167aac, NipplesSeen 0x167d4c,
	//   OnMassageFinished 0x167e54, CheckLobbyUnlocks 0x167ee8,
	//   RefreshHStatus 0x16802c, RaiseHStatus 0x168080, QueueNotice 0x168348,
	//   MeasureSnapshot 0x168400, ShowNotice 0x168558,
	//   ProcessLobbyNotices 0x168684, Hook 0x168810, OnSceneLoaded 0x168884,
	//   LobbyArrived 0x1689ac, .cctor 0x1689e0.
	//
	// HYPOTHESIS notes (Cpp2IL lost the operand/field loads at these sites):
	//   - MassageWatcher.Update: two unmanaged memory loads were dropped by the
	//     lift. The first reads MassageStateManager.State (the only instance
	//     field of the manager) and returns when it is null; the second reads
	//     MassageState+0x20, which matches the MassageState field layout seen in
	//     M1Massage/S1Massage notes (orgasm +0x28, limit +0x2c, so arousal is
	//     +0x20). Restored as `if (100f > state.arousal) return;` so the secret
	//     unlocks (and the watcher disables itself) once arousal reaches 100.
	//   - RaiseHStatus: the loop body lost `LevelAffection[i]`; restored from the
	//     identical loop in HStatus.LevelFor (comparison `p.affection <
	//     LevelAffection[i]` keeps the previous target, otherwise target = i+1).
	//     The queued notice id is built from the just-incremented hsSecurity
	//     ("h_status1." + p.hsSecurity); the lift left a raw `p + 452` read in
	//     place of the hsSecurity field load. The Changed events fire whenever
	//     the while loop incremented hsSecurity.
	//   - Unlock/QueueNotice/ProcessLobbyNotices: the unresolved List<string> calls
	//     at 0x1800025F0 and 0x1803F2F90 are List<string>.Add and List<string>.Clear
	//     (the inlined Clear body with _version/_size/Array.Clear is visible);
	//     the unresolved indirect calls are the null-checked Changed invocations.
	//   - MeasureSnapshot: the failure branch returned placeholder values; restored
	//     as month=0, day=0, boobs=0f, nipples=0f, return false.
	//   - ShowNotice: `_stack` resets to 0 when 5.5f is not greater than the elapsed
	//     time since the previous notice, otherwise increments; LobbyToast.Show gets
	//     a default Vector2 offset.
	//   - Hook: attribute argument decoded from the custom attribute blob = 0
	//     (RuntimeInitializeLoadType.AfterSceneLoad).
	public static class EroUnlocks
	{
		private enum NoticeAt
		{
			Now,
			Lobby
		}

		private class MassageWatcher : MonoBehaviour
		{
			private void Update()
			{
				MassageStateManager manager = MassageStateManager.Instance;
				if (manager == null)
				{
					return;
				}
				MassageState state = manager.State;
				if (state == null)
				{
					return;
				}
				if (100f > state.arousal)
				{
					return;
				}
				PlayerData player = Player;
				if (player != null && !IsUnlockedInSave(player, "ero_secret"))
				{
					Unlock(player, "ero_secret", NoticeAt.Now);
				}
				enabled = false;
			}
		}

		public const string MeasureUpper = "measure_upper";

		public const string MeasureLower = "measure_lower";

		public const string EroSecret = "ero_secret";

		public const string HStatus1 = "h_status1";

		public const string HStatus2 = "h_status2";

		public const string Fertility = "fertility";

		public const string LewdBody = "lewd_body";

		public const int HStatus2AffectionLevel = 4;

		public const int FertilityDays = 30;

		public const int FertilityMassages = 4;

		private const float StackStep = 72f;

		private const float StackWindow = 5.5f;

		private static float _lastNoticeTime = -100f;

		private static int _stack;

		public static event Action Changed;

		private static PlayerData Player
		{
			get
			{
				if (DataManager.instance == null)
				{
					return null;
				}
				return DataManager.instance.nowPlayer;
			}
		}

		public static bool IsUnlocked(string id)
		{
			PlayerData player = Player;
			if (player == null)
			{
				return false;
			}
			if (id == "fertility")
			{
				return player.fertilityUnlocked;
			}
			if (player.eroUnlocked != null)
			{
				return player.eroUnlocked.Contains(id);
			}
			return false;
		}

		public static bool IsUnlockedInSave(PlayerData p, string id)
		{
			if (p != null)
			{
				if (id == "fertility")
				{
					return p.fertilityUnlocked;
				}
				if (p.eroUnlocked != null)
				{
					return p.eroUnlocked.Contains(id);
				}
			}
			return false;
		}

		private static void Unlock(PlayerData p, string id, NoticeAt notice)
		{
			if (p == null)
			{
				return;
			}
			bool unlocked;
			if (id == "fertility")
			{
				unlocked = p.fertilityUnlocked;
			}
			else
			{
				unlocked = p.eroUnlocked != null && p.eroUnlocked.Contains(id);
			}
			if (unlocked)
			{
				return;
			}
			if (id != "fertility")
			{
				if (p.eroUnlocked == null)
				{
					p.eroUnlocked = new List<string>();
				}
				p.eroUnlocked.Add(id);
				if (notice == NoticeAt.Now)
				{
					ShowNotice(id);
				}
				else
				{
					if (p.eroNoticePending == null)
					{
						p.eroNoticePending = new List<string>();
					}
					if (!p.eroNoticePending.Contains(id))
					{
						p.eroNoticePending.Add(id);
					}
				}
			}
			else
			{
				p.fertilityUnlocked = true;
				p.fertilityPageSeen = false;
				FertilityCycle.NotifyChanged();
			}
			Achievements.Unlock(id);
			if (Changed != null)
			{
				Changed();
			}
		}

		public static void NipplesSeen()
		{
			PlayerData player = Player;
			if (player != null)
			{
				player.measureUpperMonth = player.currentMonth;
				player.measureUpperDate = player.currentDay;
				player.measureUpperBoobs = player.boobsS;
				player.measureUpperNipples = player.boobsS;
				player.measureUpperNippleMasturbation = player.nippleMasturbationCount;
				Unlock(player, "measure_upper", NoticeAt.Now);
				if (Changed != null)
				{
					Changed();
				}
			}
		}

		public static void OnMassageFinished(PlayerData p, string rank)
		{
			if (p != null)
			{
				if (rank != "rage")
				{
					p.massageSessionCount++;
				}
				CheckLobbyUnlocks(p);
			}
		}

		private static void CheckLobbyUnlocks(PlayerData p)
		{
			RaiseHStatus(p, NoticeAt.Lobby);
			if (!DataManager.IsDemo)
			{
				int affectionLevel = MassageState.GetAffectionLevel(p.affection);
				if (affectionLevel >= 4)
				{
					Unlock(p, "h_status2", NoticeAt.Lobby);
				}
			}
			int sessionCount = p.massageSessionCount;
			if (p.daysSinceArinArrived - 1 >= 30)
			{
				if (p.massageSessionCount <= p.fertilityGoodMassages)
				{
					sessionCount = p.fertilityGoodMassages;
				}
				if (sessionCount >= 4)
				{
					Unlock(p, "fertility", NoticeAt.Lobby);
				}
			}
		}

		public static void RefreshHStatus()
		{
			PlayerData player = Player;
			if (player != null)
			{
				RaiseHStatus(player, NoticeAt.Now);
			}
		}

		private static void RaiseHStatus(PlayerData p, NoticeAt notice)
		{
			HStatus.Ensure(p);
			int target = 1;
			for (int i = 1; i < HStatus.LevelAffection.Length; i++)
			{
				if (!(p.affection < HStatus.LevelAffection[i]))
				{
					target = i + 1;
				}
			}
			bool changed = false;
			while (p.hsSecurity < target)
			{
				p.hsSecurity++;
				changed = true;
				if (p.hsSecurity < 4)
				{
					QueueNotice(p, "h_status1." + p.hsSecurity, notice);
				}
			}
			if (p.hsSecurity >= 4)
			{
				Unlock(p, "h_status1", notice);
			}
			if (changed)
			{
				HStatus.NotifyChanged();
				if (Changed != null)
				{
					Changed();
				}
			}
		}

		private static void QueueNotice(PlayerData p, string id, NoticeAt notice)
		{
			if (notice != NoticeAt.Now)
			{
				if (p.eroNoticePending == null)
				{
					p.eroNoticePending = new List<string>();
				}
				if (!p.eroNoticePending.Contains(id))
				{
					p.eroNoticePending.Add(id);
				}
			}
			else
			{
				ShowNotice(id);
			}
		}

		public static bool MeasureSnapshot(out int month, out int day, out float boobs, out float nipples)
		{
			PlayerData player = Player;
			if (player != null)
			{
				month = player.measureUpperMonth;
				day = player.measureUpperDate;
				boobs = player.measureUpperBoobs;
				nipples = player.measureUpperNipples;
				return player.measureUpperMonth > 0;
			}
			month = 0;
			day = 0;
			boobs = 0f;
			nipples = 0f;
			return false;
		}

		public static void ShowNotice(string id)
		{
			float unscaledTime = Time.unscaledTime;
			float num = unscaledTime - _lastNoticeTime;
			_stack = ((5.5f > num) ? (_stack + 1) : 0);
			_lastNoticeTime = unscaledTime;
			Font font = null;
			if (DataManager.instance != null)
			{
				font = DataManager.instance.GetCurrentFont();
			}
			string key = "ero.notice." + id;
			string message = UIText.Get(key);
			Vector2 offset = default(Vector2);
			LobbyToast.Show(message, font, offset);
		}

		private static void ProcessLobbyNotices()
		{
			PlayerData player = Player;
			if (player == null)
			{
				return;
			}
			if (player.fertilityNoticePending)
			{
				player.fertilityNoticePending = false;
				ShowNotice("fertility");
			}
			if (player.eroNoticePending != null)
			{
				foreach (string id in player.eroNoticePending)
				{
					ShowNotice(id);
				}
				player.eroNoticePending.Clear();
			}
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Hook()
		{
			SceneManager.sceneLoaded -= OnSceneLoaded;
			SceneManager.sceneLoaded += OnSceneLoaded;
			Scene activeScene = SceneManager.GetActiveScene();
			OnSceneLoaded(activeScene, LoadSceneMode.Single);
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			if (DataManager.instance == null)
			{
				return;
			}
			if (scene.name != "Lobby")
			{
				if (UnityEngine.Object.FindFirstObjectByType<MassageStateManager>() != null)
				{
					GameObject go = new GameObject("[EroUnlocks watcher]");
					SceneManager.MoveGameObjectToScene(go, scene);
					go.AddComponent<MassageWatcher>();
				}
			}
			else
			{
				DataManager.instance.StartCoroutine(LobbyArrived());
			}
		}

		private static IEnumerator LobbyArrived()
		{
			yield return new WaitForSeconds(1.5f);
			PlayerData player = Player;
			if (player == null)
			{
				yield break;
			}
			if (SceneManager.GetActiveScene().name == "Lobby")
			{
				CheckLobbyUnlocks(player);
				ProcessLobbyNotices();
				if (MeasureBody.AllMaxed(player))
				{
					Unlock(player, "lewd_body", NoticeAt.Now);
				}
			}
		}
	}
}

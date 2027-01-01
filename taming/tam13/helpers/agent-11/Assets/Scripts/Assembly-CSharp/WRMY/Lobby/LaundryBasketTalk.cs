using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   LaundryBasketTalk::Play (RVA 0x1587a8), Routine (0x158944), StandingCG (0x1589a8),
//   NearestSpot (0x158bb4), .cctor (0x158f08) and the iterator/closure methods
//   <>c__DisplayClass6_0::<Routine>b__0 (0x220938), <Routine>d__6::MoveNext (0x2209c4).
// Play: ignored when host is null or s_walking; requires a DialogueManager that is not
// already in a dialogue; starts Routine with the current EventSystem selection.
// Routine: sets s_walking, walks the player to NearestSpot (waiting for WaitUntilArrived),
// clears s_walking, then shows FirstDialogue the first time (seenTutorials does not contain
// "laundry_towels_first") and Dialogue afterwards. On the first run it binds
// OpeningStageScript.Events(FirstDialogue, dialogueTrigger, StandingCG(), null, arinSD) as
// OnDialogueLineStart and a lambda that records "laundry_towels_first" on OnDialogueEnd.
// StandingCG: first active RectTransform named "StandingCG" under a parent named "Dialogue"
// whose gameObject belongs to a valid scene.
// NearestSpot: over playerManager.lDPlayers, picks the key present in SpotKeys ({"LD2"})
// whose playerImage.transform.position is nearest to clicked.transform.position; returns the
// matching key immediately if clicked is null; returns null when playerManager/lDPlayers is null.
// HYPOTHESIS: lifted IL dropped the y-component loads in NearestSpot's squared-distance
// calculation (locals 31/32 are uninitialized in the dump while x and z differences are
// present); restored as the full 3D dx*dx + dy*dy + dz*dz distance. The arinSD local loaded
// as unassigned slot 3 (default null) is kept as null, matching the other non-Arin callers.
// HYPOTHESIS: lifted MoveNext checks the scene validity on a previous local slot (loc2 before
// loc20 store); restored as the candidate gameObject.scene.IsValid() check indicated by the
// GameObject::get_scene / Scene::IsValid call pair.
// The lifted Play reads EventSystem::m_CurrentSelected directly; the reference assembly keeps
// that field non-public, so the public currentSelectedGameObject property (same backing field)
// is used to keep the override compilable.
namespace WRMY.Lobby
{
	public static class LaundryBasketTalk
	{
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
			if (dialogueManager == null || dialogueManager.isDialogue)
			{
				return;
			}
			PlayerManager playerManager = UnityEngine.Object.FindFirstObjectByType<PlayerManager>();
			EventSystem current = EventSystem.current;
			GameObject clicked;
			if (current != null)
			{
				clicked = EventSystem.current.currentSelectedGameObject;
			}
			else
			{
				clicked = null;
			}
			host.StartCoroutine(Routine(dialogueManager, playerManager, clicked));
		}

		private static IEnumerator Routine(DialogueManager dialogueManager, PlayerManager playerManager, GameObject clicked)
		{
			s_walking = true;
			string spot = NearestSpot(playerManager, clicked);
			if (playerManager != null && spot != null)
			{
				playerManager.ShowPlayer(spot);
				yield return playerManager.WaitUntilArrived();
			}
			s_walking = false;
			if (!(dialogueManager != null) || dialogueManager.isDialogue)
			{
				yield break;
			}
			PlayerData playerData = ((DataManager.instance != null) ? DataManager.instance.nowPlayer : null);
			if (playerData != null && playerData.seenTutorials != null && !playerData.seenTutorials.Contains(FirstSeenKey))
			{
				DialogueTrigger dialogueTrigger = UnityEngine.Object.FindFirstObjectByType<DialogueTrigger>();
				Transform transform = StandingCG();
				GameObject arinSD = null;
				Action<int> action = null;
				if (dialogueTrigger != null && transform != null)
				{
					action = OpeningStageScript.Events(FirstDialogue, dialogueTrigger, transform, null, arinSD);
				}
				dialogueManager.OnDialogueLineStart = action;
				dialogueManager.OnDialogueEnd = delegate
				{
					if (!playerData.seenTutorials.Contains(FirstSeenKey))
					{
						playerData.seenTutorials.Add(FirstSeenKey);
					}
				};
				dialogueManager.ShowDialogue(FirstDialogue);
			}
			else
			{
				dialogueManager.OnDialogueLineStart = null;
				dialogueManager.OnDialogueEnd = null;
				dialogueManager.ShowDialogue(Dialogue);
			}
		}

		private static Transform StandingCG()
		{
			RectTransform[] array = UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
			for (int i = 0; i < array.Length; i++)
			{
				if (!(array[i].name == "StandingCG"))
				{
					continue;
				}
				Transform parent = array[i].parent;
				if (!(parent != null) || !(array[i].parent.name == "Dialogue"))
				{
					continue;
				}
				Scene scene = array[i].gameObject.scene;
				if (scene.IsValid())
				{
					return array[i];
				}
			}
			return null;
		}

		private static string NearestSpot(PlayerManager playerManager, GameObject clicked)
		{
			if (!(playerManager != null) || playerManager.lDPlayers == null)
			{
				return null;
			}
			float num = float.MaxValue;
			string result = null;
			foreach (MapPlayerData lDPlayer in playerManager.lDPlayers)
			{
				if (lDPlayer == null || lDPlayer.playerImage == null)
				{
					continue;
				}
				if (Array.IndexOf(SpotKeys, lDPlayer.key) < 0)
				{
					continue;
				}
				if (clicked == null)
				{
					return lDPlayer.key;
				}
				Vector3 position = lDPlayer.playerImage.transform.position;
				Vector3 position2 = clicked.transform.position;
				float num2 = position.z - position2.z;
				float num3 = position.y - position2.y;
				float num4 = position.x - position2.x;
				float num5 = num4 * num4 + num3 * num3 + num2 * num2;
				if (num > num5)
				{
					result = lDPlayer.key;
					num = num5;
				}
			}
			return result;
		}
	}
}

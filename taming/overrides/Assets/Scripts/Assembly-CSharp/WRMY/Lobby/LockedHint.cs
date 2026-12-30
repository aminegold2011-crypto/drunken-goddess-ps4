using System;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;

namespace WRMY.Lobby
{
	public class LockedHint : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
	{
		public string id;

		private bool _over;

		private static readonly string[,] Icons = new string[5, 2]
		{
			{ "Sensitivity_X", "ero_secret" },
			{ "H-status_X", "h_status1" },
			{ "H-status_O", "h_status1" },
			{ "H-status2_X", "h_status2" },
			{ "Fertility", "fertility" }
		};

		public static LockedHint Add(GameObject target, string id)
		{
			if (target == null)
			{
				return null;
			}
			LockedHint component = target.GetComponent<LockedHint>();
			LockedHint lockedHint = ((component == null) ? target.AddComponent<LockedHint>() : component);
			if (lockedHint != null)
			{
				lockedHint.id = id;
			}
			return lockedHint;
		}

		public void OnPointerEnter(PointerEventData eventData)
		{
			_over = true;
			if (!string.IsNullOrEmpty(id) && !EroUnlocks.IsUnlocked(id))
			{
				string key = "ero.hint." + id;
				string message = UIText.Get(key);
				HintTooltip.Show(message);
			}
		}

		public void OnPointerExit(PointerEventData eventData)
		{
			if (_over)
			{
				HintTooltip.Hide();
			}
			_over = false;
		}

		private void OnDisable()
		{
			if (_over)
			{
				HintTooltip.Hide();
			}
			_over = false;
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Boot()
		{
			SceneManager.sceneLoaded -= OnSceneLoaded;
			SceneManager.sceneLoaded += OnSceneLoaded;
			Scene activeScene = SceneManager.GetActiveScene();
			OnSceneLoaded(activeScene, LoadSceneMode.Single);
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			if (!scene.isLoaded)
			{
				return;
			}
			string name = scene.name;
			if (!(name == "Lobby"))
			{
				return;
			}
			Transform[] array = Resources.FindObjectsOfTypeAll<Transform>();
			int num = 0;
			for (int i = 0; i < array.Length; i++)
			{
				Transform transform = array[i];
				if (!(transform != null))
				{
					continue;
				}
				GameObject gameObject = transform.gameObject;
				// Scene.op_Equality (unresolved @181BBCFA0): only icons in the Lobby scene.
				if (gameObject.scene != scene)
				{
					continue;
				}
				Transform parent = transform.parent;
				if (!(parent != null) || !(parent.name == "Icons"))
				{
					continue;
				}
				for (int j = 0; j < Icons.GetLength(0); j++)
				{
					if (transform.name == Icons[j, 0])
					{
						Add(transform.gameObject, Icons[j, 1]);
						num++;
					}
				}
			}
			if (num < Icons.GetLength(0))
			{
				string message = "[LockedHint] Found " + num.ToString() + " of " + Icons.GetLength(0).ToString() + " locked PC icons.";
				Debug.LogWarning(message);
			}
		}
	}
}

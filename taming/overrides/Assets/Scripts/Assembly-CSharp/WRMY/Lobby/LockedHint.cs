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

		private static readonly string[,] Icons;

		public static LockedHint Add(GameObject target, string id)
		{
			if (target != null)
			{
				if ((object)target == null)
				{
					throw new NullReferenceException();
				}
				LockedHint component = target.GetComponent<LockedHint>();
				if (component == null)
				{
					component = target.AddComponent<LockedHint>();
				}
				if (component == null)
				{
					throw new NullReferenceException();
				}
				component.id = id;
				return component;
			}
			return null;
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
			if (!scene.IsValid())
			{
				return;
			}
			if (!scene.isLoaded)
			{
				return;
			}
			if (scene.name != "Lobby")
			{
				return;
			}
			Transform[] array = Resources.FindObjectsOfTypeAll<Transform>();
			int found = 0;
			for (int i = 0; i < array.Length; i++)
			{
				if (!(array[i] != null))
				{
					continue;
				}
				GameObject gameObject = array[i].gameObject;
				// Cpp2IL lost the Scene.op_Inequality(gameObject.scene, scene) call
				// ("Method not found @181BBCFA0"); the surviving branch skips objects
				// that are not part of the loaded Lobby scene.
				if (gameObject.scene != scene)
				{
					continue;
				}
				Transform parent = array[i].parent;
				if (!(parent != null))
				{
					continue;
				}
				if (!(array[i].parent.name == "Icons"))
				{
					continue;
				}
				for (int j = 0; j < Icons.GetLength(0); j++)
				{
					if (!(array[i].name == Icons[j, 0]))
					{
						continue;
					}
					LockedHint lockedHint = Add(array[i].gameObject, Icons[j, 1]);
					found++;
				}
			}
			int total = Icons.GetLength(0);
			if (found < total)
			{
				string message = "[LockedHint] Found " + found + " of " + total + " locked PC icons.";
				Debug.LogWarning(message);
			}
		}

		static LockedHint()
		{
			// Recovered from the ten string literals surviving in the .cctor IL
			// (5 rows x 2 columns: icon object name, ero unlock id).
			Icons = new string[5, 2]
			{
				{ "Sensitivity_X", "ero_secret" },
				{ "H-status_X", "h_status1" },
				{ "H-status_O", "h_status1" },
				{ "H-status2_X", "h_status2" },
				{ "Fertility", "fertility" }
			};
		}
	}
}

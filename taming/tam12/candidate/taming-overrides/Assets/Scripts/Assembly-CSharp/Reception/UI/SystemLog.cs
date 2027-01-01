using System.Collections.Generic;
using Reception.Controllers;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class SystemLog : MonoBehaviour
	{
		public struct PendingLog
		{
			public int priority;

			public string text;
		}

		[Header("Setup")]
		[Tooltip("Parent RectTransform holding the 4 log lines")]
		public RectTransform logContainer;

		[Tooltip("Prefab/template for a single log line (a child GameObject also works)")]
		public GameObject entryTemplate;

		[Header("Layout")]
		private const int MaxEntries = 5;

		public float entryHeight = 50f;

		public float entrySpacing = 4f;

		private List<SystemLogEntry> activeEntries;

		private const float MinLogInterval = 2.5f;

		private const float BusyLogInterval = 1.5f;

		private const float RushLogInterval = 1f;

		public readonly List<PendingLog> pendingLogs;

		private float timeSinceLastShow;

		private bool startLogDone;

		public const string DanaVoiceColor = "#FFA8B0";

		public static SystemLog Instance { get; private set; }

		public static bool HasPendingLogs => Instance != null && Instance.pendingLogs.Count > 0;

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				Destroy(gameObject);
				return;
			}
			Instance = this;
			if (entryTemplate != null)
			{
				entryTemplate.SetActive(value: false);
			}
		}

		private void Update()
		{
			if (!startLogDone)
			{
				startLogDone = true;
				string text = LangManager.T("game.start");
				if (!text.StartsWith("["))
				{
					Add(text, 2);
				}
			}
			timeSinceLastShow += Time.deltaTime;
			float interval;
			if (pendingLogs.Count >= 5)
			{
				interval = RushLogInterval;
			}
			else if (pendingLogs.Count >= 2)
			{
				interval = BusyLogInterval;
			}
			else
			{
				interval = MinLogInterval;
				if (pendingLogs.Count <= 0)
				{
					goto Layout;
				}
			}
			if (!(timeSinceLastShow < interval))
			{
				// Recovered IL picks the index of the highest-priority pending log
				// (IL_0178: continue when priority[i] < priority[best]; otherwise
				// take i) through List get_Item @181007A10.
				int index = 0;
				for (int i = 1; i < pendingLogs.Count; i++)
				{
					if (pendingLogs[i].priority >= pendingLogs[index].priority)
					{
						index = i;
					}
				}
				string text2 = pendingLogs[index].text;
				pendingLogs.RemoveAt(index);
				ShowNow(text2);
				timeSinceLastShow = 0f;
			}
		Layout:
			for (int i = activeEntries.Count - 1; i >= 0; i--)
			{
				SystemLogEntry systemLogEntry = activeEntries[i];
				if (systemLogEntry != null && !systemLogEntry.destroyed)
				{
					continue;
				}
				if (systemLogEntry != null)
				{
					Destroy(systemLogEntry.gameObject);
				}
				activeEntries.RemoveAt(i);
			}
			// Layout: Cpp2IL lost the float/Vector2 arithmetic of the vertical
			// stack (IL_039b..IL_05e8 has get_pivot/get_anchoredPosition and
			// set_anchoredPosition with no surviving arithmetic or constants).
			// Structure surviving in IL: iterate i = Count-1..0, skip entries with
			// no RectTransform, height = max(entryHeight, text.preferredHeight)
			// when textComponent exists, special-case i != Count-1, then assign
			// anchoredPosition. Newest entry (last) is placed at the top (y = 0)
			// and older entries stack downward with entrySpacing between them.
			float y = 0f;
			for (int i = activeEntries.Count - 1; i >= 0; i--)
			{
				SystemLogEntry systemLogEntry2 = activeEntries[i];
				RectTransform component = systemLogEntry2.GetComponent<RectTransform>();
				if (component == null)
				{
					continue;
				}
				float height = entryHeight;
				if (systemLogEntry2.textComponent != null)
				{
					float preferredHeight = systemLogEntry2.textComponent.preferredHeight;
					if (preferredHeight > height)
					{
						height = preferredHeight;
					}
				}
				if (i != activeEntries.Count - 1)
				{
					y -= entrySpacing;
				}
				y -= height;
				Vector2 anchoredPosition = component.anchoredPosition;
				anchoredPosition.y = y;
				component.anchoredPosition = anchoredPosition;
			}
		}

		public void Add(string text, int priority = 2)
		{
			pendingLogs.Add(new PendingLog
			{
				priority = priority,
				text = text
			});
		}

		private void ShowNow(string text)
		{
			if (!(entryTemplate != null) || !(logContainer != null))
			{
				Debug.LogWarning("[SystemLog] Template or container not set");
				return;
			}
			while (activeEntries.Count >= MaxEntries)
			{
				if (activeEntries[0] != null)
				{
					Destroy(activeEntries[0].gameObject);
				}
				activeEntries.RemoveAt(0);
			}
			GameObject gameObject = Instantiate(entryTemplate, logContainer);
			gameObject.SetActive(value: true);
			SystemLogEntry component = gameObject.GetComponent<SystemLogEntry>();
			if (component != null)
			{
				if (component.textComponent != null)
				{
					component.textComponent.text = text;
				}
				component.age = 0f;
				component.fading = false;
				if (component.canvasGroup != null)
				{
					component.canvasGroup.alpha = 0f;
				}
				if (text.StartsWith(DanaVoiceColorMarker) && component.textComponent != null)
				{
					Outline component2 = component.textComponent.GetComponent<Outline>();
					Outline outline2;
					if (component2 == null)
					{
						outline2 = component.textComponent.gameObject.AddComponent<Outline>();
						// Hypothesis: IL pushes a Vector2 (effectDistance) and a
						// Color (effectColor) struct whose constants were lost
						// (Cpp2IL unmanaged/struct load). effectDistance is left
						// at its default; effectColor uses opaque black outline
						// for readability of the pink Dana voice text.
						outline2.effectColor = Color.black;
					}
					else
					{
						outline2 = component2;
					}
					outline2.effectColor = Color.black;
				}
				activeEntries.Add(component);
			}
			else
			{
				Debug.LogError("[SystemLog] Template has no SystemLogEntry component");
				Destroy(gameObject);
			}
		}

		private const string DanaVoiceColorMarker = "<color=#FFA8B0>";

		public static void Log(string text, int priority = 2)
		{
			if (Instance != null)
			{
				Instance.Add(text, priority);
			}
		}

		public static void LogKey(string key, int priority = 2)
		{
			string text = LangManager.T(key);
			if (key.StartsWith("dana."))
			{
				text = "<color=#FFA8B0>" + text + "</color>";
			}
			if (Instance != null)
			{
				Instance.Add(text, priority);
			}
		}

		public SystemLog()
		{
			activeEntries = new List<SystemLogEntry>();
			pendingLogs = new List<PendingLog>();
			timeSinceLastShow = 999f;
		}
	}
}

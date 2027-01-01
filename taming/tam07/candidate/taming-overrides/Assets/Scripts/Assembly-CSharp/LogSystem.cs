using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

public class LogSystem : MonoBehaviour
{
	private class LogEntry
	{
		public GameObject logObject;

		public Text textComponent;

		public float createdTime;

		public int originalIndex;

		public LogEntry(GameObject obj, Text text, int index)
		{
			logObject = obj;
			textComponent = text;
			originalIndex = index;
			createdTime = Time.time;
		}
	}

	[Header("Log Settings")]
	[SerializeField]
	private Transform logContainer;

	[SerializeField]
	private GameObject logTextPrefab;

	[SerializeField]
	private float logLifetime = 20f;

	[SerializeField]
	private float fadeSpeed = 2f;

	[SerializeField]
	private int maxLogCount = 8;

	[SerializeField]
	private Color increaseColor = Color.green;

	[SerializeField]
	private Color decreaseColor = Color.red;

	private List<LogEntry> logEntries = new List<LogEntry>();

	public static LogSystem instance;

	private void Awake()
	{
		if (instance != null)
		{
			Object.Destroy(base.gameObject);
			return;
		}
		instance = this;
	}

	public static void LogIncrease(string statName, float value)
	{
		if (instance != null)
		{
			instance.AddLog(statName, value, isIncrease: true);
		}
	}

	public static void LogDecrease(string statName, float value)
	{
		if (instance != null)
		{
			instance.AddLog(statName, Mathf.Abs(value), isIncrease: false);
		}
	}

	public static void LogSpecial(string logKey, params object[] args)
	{
		if (instance != null)
		{
			instance.AddSpecialLog(logKey, args);
		}
	}

	private void AddLog(string statName, float value, bool isIncrease)
	{
		string suffix = (isIncrease ? "_increase" : "_decrease");
		string format = string.Format(LanguageManager.GetText("log_" + statName + suffix), "{VALUE}");
		Color color = (isIncrease ? increaseColor : decreaseColor);
		string newValue = string.Format("<color=#{0}>{1}</color>", ColorUtility.ToHtmlStringRGB(color), Mathf.RoundToInt(value));
		string text = format.Replace("{VALUE}", newValue);
		GameObject gameObject = Object.Instantiate(logTextPrefab, logContainer);
		Text component = gameObject.GetComponent<Text>();
		component.text = text;
		LogEntry logEntry = new LogEntry(gameObject, component, logEntries.Count);
		logEntries.Add(logEntry);
		if (logEntries.Count > maxLogCount)
		{
			ForceRemoveTopLog();
		}
		StartCoroutine(RemoveLogAfterTime(logEntry));
	}

	private void AddSpecialLog(string logKey, params object[] args)
	{
		string text = string.Format(LanguageManager.GetText(logKey), args);
		GameObject gameObject = Object.Instantiate(logTextPrefab, logContainer);
		Text component = gameObject.GetComponent<Text>();
		component.text = text;
		LogEntry logEntry = new LogEntry(gameObject, component, logEntries.Count);
		logEntries.Add(logEntry);
		if (logEntries.Count > maxLogCount)
		{
			ForceRemoveTopLog();
		}
		StartCoroutine(RemoveLogAfterTime(logEntry));
	}

	private void ForceRemoveTopLog()
	{
		if (logEntries.Count != 0)
		{
			LogEntry logEntry = logEntries[0];
			logEntries.RemoveAt(0);
			if (logEntry.logObject != null)
			{
				Object.Destroy(logEntry.logObject);
			}
		}
	}

	private IEnumerator RemoveLogAfterTime(LogEntry entry)
	{
		while (true)
		{
			yield return new WaitForSeconds(logLifetime);
			if (entry.logObject == null || !logEntries.Contains(entry))
			{
				yield break;
			}
			while (logEntries.Count > 0)
			{
				if (logEntries[0] == entry)
				{
					yield return StartCoroutine(RemoveTopLog());
					break;
				}
				yield return new WaitForSeconds(0.1f);
			}
		}
	}

	private IEnumerator RemoveTopLog()
	{
		if (logEntries.Count == 0)
		{
			yield break;
		}
		LogEntry topEntry = logEntries[0];
		if (topEntry.logObject == null)
		{
			logEntries.RemoveAt(0);
			yield break;
		}
		CanvasGroup canvasGroup = topEntry.logObject.GetComponent<CanvasGroup>();
		if (canvasGroup == null)
		{
			canvasGroup = topEntry.logObject.AddComponent<CanvasGroup>();
		}
		float timer = 0f;
		while (timer < 1f)
		{
			if (topEntry.logObject == null || canvasGroup == null)
			{
				break;
			}
			timer += Time.deltaTime * fadeSpeed;
			float t = timer;
			if (t > 1f)
			{
				t = 1f;
			}
			else if (t < 0f)
			{
				t = 0f;
			}
			canvasGroup.alpha = 1f - t;
			yield return null;
		}
		if (logEntries.Count > 0 && logEntries[0] == topEntry)
		{
			logEntries.RemoveAt(0);
		}
		if (topEntry.logObject != null)
		{
			Object.Destroy(topEntry.logObject);
		}
		yield return new WaitForSeconds(0.1f);
	}
}

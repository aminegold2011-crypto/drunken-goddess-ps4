using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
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
			float time = Time.time;
			originalIndex = index;
			createdTime = time;
		}
	}

	[CompilerGenerated]
	private sealed class _003CRemoveLogAfterTime_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public LogSystem _003C_003E4__this;

		public LogEntry entry;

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
		public _003CRemoveLogAfterTime_003Ed__17(int _003C_003E1__state)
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
			//IL_0328: Expected I4, but got I8
			//IL_038b: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0358: Expected F4, but got I
			//IL_00a4: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_0086: Expected I4, but got I8
			//IL_0071: Expected I4, but got I8
			//IL_019b: Expected Obj, but got I
			//IL_025c: Expected Obj, but got I
			//IL_014f: Expected Obj, but got I
			//IL_01fb: Expected Obj, but got I
			//IL_02bc: Expected Obj, but got I
			MonoBehaviour monoBehaviour = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						if ((nint)obj2 != 1)
						{
							goto IL_005c;
						}
						_003C_003E1__state = -1;
						return false;
					}
					_003C_003E1__state = -1;
					goto IL_016c;
				}
				LogEntry logEntry = entry;
				_003C_003E1__state = -1;
				if (entry != null)
				{
					if (!(logEntry.logObject != null))
					{
						goto IL_005c;
					}
					if ((object)_003C_003E4__this != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+60]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+60]");
							if (!((List<object>)0).Contains(entry))
							{
								goto IL_005c;
							}
							goto IL_016c;
						}
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+30]");
					WaitForSeconds waitForSeconds = new WaitForSeconds(0f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
			}
			goto IL_037d;
			IL_016c:
			if ((object)_003C_003E4__this != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+60]");
				List<LogEntry> list = (List<LogEntry>)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+60]");
				if ((nint)0 != 0)
				{
					if (list._size > 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+60]");
						LogEntry logEntry2 = ((List<LogEntry>)0)[0];
						if (logEntry2 != entry)
						{
							WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.1f);
							_003C_003E2__current = waitForSeconds2;
							_003C_003E1__state = 2;
							return true;
						}
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+60]");
					List<LogEntry> list2 = (List<LogEntry>)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+60]");
					if ((nint)0 != 0)
					{
						if (list2._size > 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+60]");
							LogEntry logEntry3 = ((List<LogEntry>)0)[0];
							if (logEntry3 == entry)
							{
								_003CRemoveTopLog_003Ed__18 routine = new _003CRemoveTopLog_003Ed__18(0)
								{
									_003C_003E1__state = 0,
									_003C_003E4__this = _003C_003E4__this
								};
								Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
								_003C_003E2__current = coroutine;
								_003C_003E1__state = 3;
								return true;
							}
						}
						goto IL_005c;
					}
				}
			}
			goto IL_037d;
			IL_005c:
			return false;
			IL_037d:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
		}
	}

	[CompilerGenerated]
	private sealed class _003CRemoveTopLog_003Ed__18 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public LogSystem _003C_003E4__this;

		private LogEntry _003CtopEntry_003E5__2;

		private CanvasGroup _003CcanvasGroup_003E5__3;

		private float _003Ctimer_003E5__4;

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
		public _003CRemoveTopLog_003Ed__18(int _003C_003E1__state)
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
			//IL_007a: Expected I4, but got I8
			//IL_0601: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_0066: Expected I4, but got I8
			//IL_0052: Expected I4, but got I8
			//IL_03a9: Expected F4, but got I4
			LogSystem logSystem = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj == 1)
					{
						_003C_003E1__state = -1;
					}
					goto IL_062a;
				}
				_003C_003E1__state = -1;
				goto IL_0638;
			}
			_003C_003E1__state = -1;
			if ((object)_003C_003E4__this != null)
			{
				List<LogEntry> logEntries = logSystem.logEntries;
				if (logSystem.logEntries != null)
				{
					if (logEntries._size == 0)
					{
						goto IL_062a;
					}
					LogEntry logEntry = logSystem.logEntries[0];
					_003CtopEntry_003E5__2 = logEntry;
					LogEntry logEntry2 = _003CtopEntry_003E5__2;
					if (_003CtopEntry_003E5__2 != null)
					{
						if (logEntry2.logObject != null)
						{
							LogEntry logEntry3 = _003CtopEntry_003E5__2;
							if (_003CtopEntry_003E5__2 != null && (object)logEntry3.logObject != null)
							{
								CanvasGroup component = logEntry3.logObject.GetComponent<CanvasGroup>();
								_003CcanvasGroup_003E5__3 = component;
								if (_003CcanvasGroup_003E5__3 == null)
								{
									LogEntry logEntry4 = _003CtopEntry_003E5__2;
									if (_003CtopEntry_003E5__2 == null || (object)logEntry4.logObject == null)
									{
										goto IL_05f3;
									}
									CanvasGroup canvasGroup = logEntry4.logObject.AddComponent<CanvasGroup>();
									_003CcanvasGroup_003E5__3 = canvasGroup;
								}
								_003Ctimer_003E5__4 = 0f;
								goto IL_0638;
							}
						}
						else if (logSystem.logEntries != null)
						{
							logSystem.logEntries.RemoveAt(0);
							goto IL_062a;
						}
					}
				}
			}
			goto IL_05f3;
			IL_062a:
			return false;
			IL_0402:
			if ((object)_003C_003E4__this != null)
			{
				List<LogEntry> logEntries2 = logSystem.logEntries;
				if (logSystem.logEntries != null)
				{
					if (logEntries2._size > 0)
					{
						LogEntry logEntry5 = logSystem.logEntries[0];
						if (logEntry5 == _003CtopEntry_003E5__2)
						{
							if (logSystem.logEntries == null)
							{
								goto IL_05f3;
							}
							logSystem.logEntries.RemoveAt(0);
						}
					}
					LogEntry logEntry6 = _003CtopEntry_003E5__2;
					if (_003CtopEntry_003E5__2 != null)
					{
						if (logEntry6.logObject != null)
						{
							LogEntry logEntry7 = _003CtopEntry_003E5__2;
							if (_003CtopEntry_003E5__2 == null)
							{
								goto IL_05f3;
							}
							UnityEngine.Object.Destroy(logEntry7.logObject);
						}
						WaitForSeconds waitForSeconds = new WaitForSeconds(0.1f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						return true;
					}
				}
			}
			goto IL_05f3;
			IL_05f3:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0638:
			if (!(1f > _003Ctimer_003E5__4))
			{
				goto IL_0402;
			}
			LogEntry logEntry8 = _003CtopEntry_003E5__2;
			if (_003CtopEntry_003E5__2 != null)
			{
				if (!(logEntry8.logObject != null) || !(_003CcanvasGroup_003E5__3 != null))
				{
					goto IL_0402;
				}
				float deltaTime = Time.deltaTime;
				if ((object)_003C_003E4__this != null)
				{
					float num = deltaTime * logSystem.fadeSpeed;
					float num2 = (_003Ctimer_003E5__4 = num + _003Ctimer_003E5__4);
					if (!(0f > num2))
					{
						if (num2 > 1f)
						{
							num2 = 1f;
						}
					}
					else
					{
						num2 = 0f;
					}
					if ((object)_003CcanvasGroup_003E5__3 != null)
					{
						float num3 = num2 * -1f;
						float alpha = num3 + 1f;
						_003CcanvasGroup_003E5__3.alpha = alpha;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			goto IL_05f3;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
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
	private Color increaseColor;

	[SerializeField]
	private Color decreaseColor;

	private List<LogEntry> logEntries;

	public static LogSystem instance;

	private void Awake()
	{
		if (instance != null)
		{
			GameObject obj = gameObject;
			UnityEngine.Object.Destroy(obj);
		}
		else
		{
			instance = this;
		}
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
		//IL_003d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0042: Expected F4, but got Unknown
		if (instance != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			float value2 = value & 0;
			instance.AddLog(statName, value2, isIncrease: false);
		}
	}

	public static void LogSpecial(string logKey, params object[] args)
	{
		if (instance != null)
		{
			instance.AddSpecialLog(logKey, args);
		}
	}

	private unsafe void AddLog(string statName, float value, bool isIncrease)
	{
		//IL_0042: Expected I, but got Obj
		//IL_0472: Expected VT, but got Ref
		//IL_01ca: Unknown result type (might be due to invalid IL or missing references)
		//IL_01cf: Expected Obj, but got Unknown
		//IL_011c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0121: Expected Obj, but got Unknown
		//IL_02ae: Expected I, but got Obj
		string text = "_increase";
		if (!isIncrease)
		{
			text = "_decrease";
		}
		string key = "log_" + statName + text;
		object[] array = new object[1];
		bool flag = "{VALUE}" == null;
		string text2 = "{VALUE}";
		if (!flag)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			if (obj == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj2 = default;
				throw obj2;
			}
			text2 = "{VALUE}";
		}
		array[0] = text2;
		string text3 = LanguageManager.GetText(key);
		string text4 = string.Format(text3, array);
		if (isIncrease)
		{
		}
		float num2 = default;
		string arg = ColorUtility.ToHtmlStringRGB((Color)(&num2));
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtss2sd xmm0,xmm6\"");
		if (!(value < 0f))
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1308");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,qword ptr [181F44A50h]\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018056F2B0h\"");
			if (value == 0f)
			{
				object obj3 = num2 & 1;
				bool flag2 = obj3 == null;
				float num3 = num2;
				if (!flag2)
				{
					num3 = num2 + 1f;
				}
			}
			else
			{
				float num4 = value + 0.5f;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
				float num3 = num4;
			}
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1308");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,qword ptr [181F44A88h]\"");
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018056F2F0h\"");
			if (value == 0f)
			{
				object obj4 = num2 & 1;
				bool flag3 = obj4 == null;
				float num3 = num2;
				if (!flag3)
				{
					num3 = num2 - 1f;
				}
			}
			else
			{
				float num5 = value - 0.5f;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1E84");
				float num3 = num5;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvttss2si eax,xmm0\"");
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg2 = default;
		string newValue = $"<color=#{arg}>{arg2}</color>";
		string text5 = text4.Replace("{VALUE}", newValue);
		GameObject gameObject = UnityEngine.Object.Instantiate(logTextPrefab, logContainer);
		Text component = gameObject.GetComponent<Text>();
		nint num6 = (nint)component;
		component.text = text5;
		List<LogEntry> list = logEntries;
		LogEntry logEntry = null;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		logEntry.logObject = gameObject;
		logEntry.textComponent = component;
		float time = Time.time;
		logEntry.createdTime = time;
		logEntry.originalIndex = list._size;
		List<object> list2 = (List<object>)(object)logEntries;
		int version = list2._version + 1;
		list2._version = version;
		object[] items = list2._items;
		if (list2._size >= items.Length)
		{
			list2.AddWithResize((object)logEntry);
		}
		else
		{
			int size = list2._size + 1;
			list2._size = size;
			int num7 = default;
			items[num7] = logEntry;
		}
		List<LogEntry> list3 = logEntries;
		if (list3._size > maxLogCount)
		{
			ForceRemoveTopLog();
		}
		IEnumerator routine = RemoveLogAfterTime(logEntry);
		Coroutine coroutine = StartCoroutine(routine);
	}

	private void AddSpecialLog(string logKey, params object[] args)
	{
		//IL_0066: Expected I, but got Obj
		string text = LanguageManager.GetText(logKey);
		string text2 = string.Format(text, args);
		GameObject gameObject = UnityEngine.Object.Instantiate(logTextPrefab, logContainer);
		Text component = gameObject.GetComponent<Text>();
		nint num = (nint)component;
		component.text = text2;
		List<LogEntry> list = logEntries;
		LogEntry logEntry = null;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		logEntry.logObject = gameObject;
		logEntry.textComponent = component;
		float time = Time.time;
		logEntry.createdTime = time;
		logEntry.originalIndex = list._size;
		List<object> list2 = (List<object>)(object)logEntries;
		int version = list2._version + 1;
		list2._version = version;
		object[] items = list2._items;
		if (list2._size >= items.Length)
		{
			list2.AddWithResize((object)logEntry);
		}
		else
		{
			int size = list2._size + 1;
			list2._size = size;
			int num2 = default;
			items[num2] = logEntry;
		}
		List<LogEntry> list3 = logEntries;
		if (list3._size > maxLogCount)
		{
			ForceRemoveTopLog();
		}
		IEnumerator routine = RemoveLogAfterTime(logEntry);
		Coroutine coroutine = StartCoroutine(routine);
	}

	private void ForceRemoveTopLog()
	{
		List<LogEntry> list = logEntries;
		if (list._size != 0)
		{
			LogEntry logEntry = list[0];
			logEntries.RemoveAt(0);
			if (logEntry.logObject != null)
			{
				UnityEngine.Object.Destroy(logEntry.logObject);
			}
		}
	}

	[IteratorStateMachine(typeof(_003CRemoveLogAfterTime_003Ed__17))]
	private IEnumerator RemoveLogAfterTime(LogEntry entry)
	{
		_003CRemoveLogAfterTime_003Ed__17 obj = new _003CRemoveLogAfterTime_003Ed__17(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.entry = entry;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CRemoveTopLog_003Ed__18))]
	private IEnumerator RemoveTopLog()
	{
		_003CRemoveTopLog_003Ed__18 obj = new _003CRemoveTopLog_003Ed__18(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public LogSystem()
	{
		//IL_003f: Expected VT, but got I
		//IL_0051: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44E30]");
		increaseColor = (Color)0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44E20]");
		decreaseColor = (Color)0;
		List<LogEntry> list = new List<LogEntry>();
		logEntries = list;
	}
}

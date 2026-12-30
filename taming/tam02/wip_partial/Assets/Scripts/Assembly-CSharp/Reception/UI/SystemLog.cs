using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Controllers;
using UnityEngine;
using UnityEngine.UI;

namespace Reception.UI
{
	public class SystemLog : MonoBehaviour
	{
		private struct PendingLog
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

		private readonly List<PendingLog> pendingLogs;

		private float timeSinceLastShow;

		private bool startLogDone;

		public const string DanaVoiceColor = "#FFA8B0";

		public static SystemLog Instance { get; private set; }

		public static bool HasPendingLogs
		{
			get
			{
				//IL_0103: Expected I4, but got Obj
				//IL_0078: Expected Obj, but got I
				//IL_0088: Unknown result type (might be due to invalid IL or missing references)
				//IL_008d: Expected Obj, but got Unknown
				bool flag = Instance != null;
				if (!flag)
				{
					return flag;
				}
				SystemLog systemLog = Instance;
				if ((object)Instance != null)
				{
					List<PendingLog> list = systemLog.pendingLogs;
					if (systemLog.pendingLogs != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						nint num = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						object obj = num ^ 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						object obj2 = 0 & obj;
						bool flag2 = (nint)obj2 < 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						bool flag3 = (nint)0 < (nint)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v142 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						bool flag4 = (nint)0 == 0;
						bool flag5 = flag3 == flag2;
						bool flag6 = !flag4;
						return flag6 & flag5;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				GameObject obj = gameObject;
				UnityEngine.Object.Destroy(obj);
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
			//IL_034b: Expected Obj, but got I4
			//IL_05a4: Expected Obj, but got I4
			//IL_048e: Expected Obj, but got I4
			//IL_05ce: Expected VT, but got F4
			if (!startLogDone)
			{
				startLogDone = true;
				string text = LangManager.T("game.start");
				if (!text.StartsWith("["))
				{
					Add(text);
				}
			}
			float deltaTime = Time.deltaTime;
			List<PendingLog> list = pendingLogs;
			float num = (timeSinceLastShow = deltaTime + timeSinceLastShow);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v242 @ rax_v50 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
			float num2;
			if ((nint)0 >= (nint)5)
			{
				num2 = 1f;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v242 @ rax_v50 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
				if ((nint)0 >= (nint)2)
				{
					num2 = 1.5f;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v242 @ rax_v50 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
					bool flag = (nint)0 <= (nint)0;
					num2 = 2.5f;
					if (flag)
					{
						goto IL_0527;
					}
				}
			}
			if (!(num < num2))
			{
				int index = 0;
				int num3 = 1;
				int num4 = 1;
				object obj = default;
				object obj2 = default;
				while (true)
				{
					int num5 = num4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v242 @ rax_v50 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
					if ((nint)num5 >= (nint)0)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2))
					{
						index = num3;
					}
					list = pendingLogs;
					num3++;
					num4 = num3;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181007A10");
				pendingLogs.RemoveAt(index);
				string text2 = default;
				ShowNow(text2);
				timeSinceLastShow = 0f;
			}
			goto IL_0527;
			IL_0527:
			List<SystemLogEntry> list2 = activeEntries;
			bool flag2 = (nint)activeEntries < 0;
			int num6 = list2._size - 1;
			if (!flag2)
			{
				object obj4;
				do
				{
					SystemLogEntry systemLogEntry = activeEntries[num6];
					bool flag3;
					if (systemLogEntry != null)
					{
						SystemLogEntry systemLogEntry2 = activeEntries[num6];
						flag3 = (systemLogEntry2.destroyed ? 1 : 0) < (false ? 1 : 0);
						if (!systemLogEntry2.destroyed)
						{
							goto IL_0332;
						}
					}
					SystemLogEntry systemLogEntry3 = activeEntries[num6];
					if (systemLogEntry3 != null)
					{
						SystemLogEntry systemLogEntry4 = activeEntries[num6];
						GameObject obj3 = systemLogEntry4.gameObject;
						UnityEngine.Object.Destroy(obj3);
					}
					flag3 = (nint)activeEntries < 0;
					activeEntries.RemoveAt(num6);
					goto IL_0332;
					IL_0332:
					num6--;
					obj4 = !flag3;
				}
				while (obj4 != null);
			}
			List<SystemLogEntry> list3 = activeEntries;
			bool flag4 = (nint)activeEntries < 0;
			int num7 = list3._size - 1;
			if (flag4)
			{
				return;
			}
			float num8 = default;
			object obj6;
			do
			{
				SystemLogEntry systemLogEntry5 = activeEntries[num7];
				RectTransform component = systemLogEntry5.GetComponent<RectTransform>();
				bool flag5 = component == null;
				bool flag6 = (flag5 ? 1 : 0) < (false ? 1 : 0);
				if (!flag5)
				{
					SystemLogEntry systemLogEntry6 = activeEntries[num7];
					if (systemLogEntry6.textComponent != null)
					{
						float preferredHeight = systemLogEntry6.textComponent.preferredHeight;
						if (entryHeight > num)
						{
						}
					}
					List<SystemLogEntry> list4 = activeEntries;
					object obj5 = list4._size - 1;
					if (num7 != (nint)obj5)
					{
						flag6 = (nint)component < 0;
						Vector2 pivot = component.pivot;
						num = num8;
					}
					else
					{
						flag6 = (nint)component < 0;
						num = num8;
					}
					component.anchoredPosition = (Vector2)num;
					Vector2 anchoredPosition = component.anchoredPosition;
					Vector2 pivot2 = component.pivot;
				}
				num7--;
				obj6 = !flag6;
			}
			while (obj6 != null);
		}

		public unsafe void Add(string text, int priority = 2)
		{
			//IL_0028: Expected Obj, but got I
			//IL_007d: Expected Obj, but got I
			//IL_009d: Expected Obj, but got I
			//IL_0066: Expected VT, but got Ref
			List<PendingLog> list = pendingLogs;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v33 @ rbx_v2 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+1C]");
			_ = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v33 @ rbx_v2 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+10]");
			object obj = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v33 @ rbx_v2 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
			nint num = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v54 @ rcx_v5+18]");
			if (num >= 0)
			{
				object obj2 = default;
				list.AddWithResize((PendingLog)(&obj2));
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v33 @ rbx_v2 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
			object obj3 = (nint)0 + (nint)1;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v33 @ rbx_v2 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
			object obj4 = (nint)0 + (nint)2;
			object obj5 = obj4 + obj4;
		}

		private unsafe void ShowNow(string text)
		{
			//IL_02c7: Expected VT, but got Ref
			if (entryTemplate != null && logContainer != null)
			{
				List<SystemLogEntry> list = activeEntries;
				while (list._size >= 5)
				{
					SystemLogEntry systemLogEntry = activeEntries[0];
					if (systemLogEntry != null)
					{
						SystemLogEntry systemLogEntry2 = activeEntries[0];
						GameObject obj = systemLogEntry2.gameObject;
						UnityEngine.Object.Destroy(obj);
					}
					activeEntries.RemoveAt(0);
					list = activeEntries;
				}
				GameObject gameObject = UnityEngine.Object.Instantiate(entryTemplate, logContainer);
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
					if (text.StartsWith("<color=#FFA8B0>") && component.textComponent != null)
					{
						Outline component2 = component.textComponent.GetComponent<Outline>();
						Outline outline2;
						if (component2 == null)
						{
							GameObject gameObject2 = component.textComponent.gameObject;
							Outline outline = gameObject2.AddComponent<Outline>();
							Vector2 effectDistance = default;
							outline.effectDistance = effectDistance;
							outline2 = outline;
						}
						else
						{
							outline2 = component2;
						}
						object obj2 = default;
						outline2.effectColor = (Color)(&obj2);
					}
					List<object> list2 = (List<object>)(object)activeEntries;
					int version = list2._version + 1;
					list2._version = version;
					object[] items = list2._items;
					if (list2._size >= items.Length)
					{
						list2.AddWithResize((object)component);
						return;
					}
					int size = list2._size + 1;
					list2._size = size;
					int num = default;
					items[num] = component;
				}
				else
				{
					Debug.LogError("[SystemLog] Template has no SystemLogEntry component");
					UnityEngine.Object.Destroy(gameObject);
				}
			}
			else
			{
				Debug.LogWarning("[SystemLog] Template or container not set");
			}
		}

		public static void Log(string text, int priority = 2)
		{
			if ((object)Instance != null)
			{
				Instance.Add(text, priority);
			}
		}

		public static void LogKey(string key, int priority = 2)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6989]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string text = LangManager.T(key);
			bool flag = key.StartsWith("dana.");
			bool flag2 = !flag;
			string text2 = text;
			if (!flag2)
			{
				string text3 = "<color=#FFA8B0>" + text + "</color>";
				text2 = text3;
			}
			if ((object)Instance != null)
			{
				Instance.Add(text2, priority);
			}
		}

		public SystemLog()
		{
			List<SystemLogEntry> list = new List<SystemLogEntry>();
			activeEntries = list;
			pendingLogs = new List<PendingLog>();
			timeSinceLastShow = 999f;
		}
	}
}

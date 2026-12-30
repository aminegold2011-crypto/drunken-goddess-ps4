using System;
using System.IO;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using WRMY.Lobby;

public class DataManager : MonoBehaviour
{
	public static DataManager instance;

	[Header("Font by langs")]
	[SerializeField]
	private Font[] fonts;

	[CompilerGenerated]
	private static Action m_OnLanguageChanged;

	public PlayerData nowPlayer;

	public static readonly bool DemoBuild = true;

	public string path;

	public int nowSlot;

	public static bool SuppressAutoSave;

	private static readonly int[] DaysInMonth = new int[12]
	{
		31, 28, 31, 30, 31, 30, 31, 31, 30, 31,
		30, 31
	};

	public static bool IsDemo
	{
		get
		{
			//IL_00b1: Expected I4, but got Obj
			if (DemoBuild)
			{
				return true;
			}
			if (instance != null)
			{
				DataManager dataManager = instance;
				if ((object)instance != null)
				{
					if (dataManager.nowPlayer == null)
					{
						goto IL_009d;
					}
					DataManager dataManager2 = instance;
					if ((object)instance != null)
					{
						PlayerData playerData = dataManager2.nowPlayer;
						if (dataManager2.nowPlayer != null)
						{
							return playerData.isDemo;
						}
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
			goto IL_009d;
			IL_009d:
			return false;
		}
	}

	public static event Action OnLanguageChanged
	{
		[CompilerGenerated]
		add
		{
			//IL_004f: Expected I, but got Obj
			//IL_0098: Expected Obj, but got I
			Delegate obj = DataManager.m_OnLanguageChanged;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, value);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						break;
					}
				}
				nint num = (nint)typeof(DataManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<DataManager>)+B8]");
				object obj4 = (nint)0 + (nint)8;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj;
				obj = obj5;
				if (!flag3)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
		[CompilerGenerated]
		remove
		{
			//IL_004f: Expected I, but got Obj
			//IL_0098: Expected Obj, but got I
			Delegate obj = DataManager.m_OnLanguageChanged;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						break;
					}
				}
				nint num = (nint)typeof(DataManager);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v154 @ rcx_v6 (Il2CppClass<DataManager>)+B8]");
				object obj4 = (nint)0 + (nint)8;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj;
				obj = obj5;
				if (!flag3)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
	}

	public static void NotifyLanguageChanged()
	{
		Action onLanguageChanged = DataManager.m_OnLanguageChanged;
		if (DataManager.m_OnLanguageChanged != null)
		{
			IntPtr invoke_impl = ((Delegate)onLanguageChanged).invoke_impl;
			IntPtr method = ((Delegate)onLanguageChanged).method;
			IntPtr method_code = ((Delegate)onLanguageChanged).method_code;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v53 @ rax_v5 (System.IntPtr) (should have been resolved before IL gen)");
		}
	}

	public Font GetFont(int language)
	{
		if (fonts != null && language >= 0)
		{
			Font[] array = fonts;
			if (language < array.Length)
			{
				if (language < array.Length)
				{
					return array[language];
				}
				return (Font)(object)new IndexOutOfRangeException();
			}
		}
		return null;
	}

	public Font GetCurrentFont()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6726]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		int num = PlayerPrefs.GetInt("Language", 1);
		if (fonts != null)
		{
			Font[] array = fonts;
			if (num < array.Length)
			{
				if (num < array.Length)
				{
					return array[num];
				}
				return (Font)(object)new IndexOutOfRangeException();
			}
		}
		return null;
	}

	private void Awake()
	{
		if (!(instance == null))
		{
			GameObject obj = gameObject;
			UnityEngine.Object.Destroy(obj);
			return;
		}
		instance = this;
		Transform transform = base.transform;
		transform.parentInternal = null;
		GameObject target = gameObject;
		UnityEngine.Object.DontDestroyOnLoad(target);
		string persistentDataPath = Application.persistentDataPath;
		string text = persistentDataPath + "/";
		path = text;
	}

	public unsafe void SaveData()
	{
		//IL_004c: Unknown result type (might be due to invalid IL or missing references)
		//IL_0051: Expected I4, but got Unknown
		PlayerData playerData = nowPlayer;
		DateTime now = DateTime.Now;
		DateTime dateTime = default;
		string lastSaveTime = dateTime.ToString("yyyy-MM-ddTHH:mm:ss");
		playerData.lastSaveTime = lastSaveTime;
		string contents = JsonUtility.ToJson(nowPlayer);
		int num = this + 56;
		string text = ((int*)num)->ToString();
		string text2 = path + text;
		File.WriteAllText(text2, contents);
	}

	public void AutoSave()
	{
		if (!SuppressAutoSave)
		{
			PlayerData playerData = nowPlayer;
			DateTime now = DateTime.Now;
			DateTime dateTime = default;
			string lastSaveTime = dateTime.ToString("yyyy-MM-ddTHH:mm:ss");
			playerData.lastSaveTime = lastSaveTime;
			string contents = JsonUtility.ToJson(nowPlayer);
			int num = default;
			string text = num.ToString();
			string text2 = path + text;
			File.WriteAllText(text2, contents);
		}
	}

	public unsafe void LoadData()
	{
		//IL_0028: Unknown result type (might be due to invalid IL or missing references)
		//IL_002d: Expected I4, but got Unknown
		int num = this + 56;
		string text = ((int*)num)->ToString();
		string text2 = path + text;
		string json = File.ReadAllText(text2);
		PlayerData playerData = JsonUtility.FromJson<PlayerData>(json);
		nowPlayer = playerData;
	}

	public PlayerData PeekSlot(int slot)
	{
		int num = default;
		string text = num.ToString();
		string text2 = path + text;
		if (File.Exists(text2))
		{
			string json = File.ReadAllText(text2);
			return JsonUtility.FromJson<PlayerData>(json);
		}
		return null;
	}

	public void AdvanceGameDate()
	{
		//IL_01d0: Expected Obj, but got I4
		PlayerData playerData = nowPlayer;
		playerData.receptionPlayedToday = false;
		PlayerData playerData2 = nowPlayer;
		playerData2.receptionOrgasmCountToday = 0;
		PlayerData playerData3 = nowPlayer;
		playerData3.receptionReputationDecreased = false;
		PlayerData playerData4 = nowPlayer;
		playerData4.receptionFemaleRatioDecreased = false;
		PlayerData playerData5 = nowPlayer;
		playerData5.receptionRoute1Failed = false;
		PlayerData playerData6 = nowPlayer;
		playerData6.lobbyCustomersRolled = false;
		PlayerData playerData7 = nowPlayer;
		playerData7.arinMassageLate = false;
		PlayerData playerData8 = nowPlayer;
		playerData8.arinChatCountToday = 0;
		PlayerData playerData9 = nowPlayer;
		playerData9.aloneDayNoticeShown = false;
		PlayerData playerData10 = nowPlayer;
		if (playerData10.receptionRageDaysLeft > 0)
		{
			int receptionRageDaysLeft = playerData10.receptionRageDaysLeft - 1;
			playerData10.receptionRageDaysLeft = receptionRageDaysLeft;
		}
		PlayerData playerData11 = nowPlayer;
		if (playerData11._shopState != 0)
		{
			playerData11._shopState = 0;
		}
		PlayerData playerData12 = nowPlayer;
		int currentDay = playerData12.currentDay + 1;
		playerData12.currentDay = currentDay;
		PlayerData playerData13 = nowPlayer;
		int[] daysInMonth = DaysInMonth;
		PlayerData playerData14 = nowPlayer;
		object obj = playerData14.currentMonth - 1;
		if (playerData13.currentDay > daysInMonth[obj])
		{
			PlayerData playerData15 = nowPlayer;
			playerData15.currentDay = 1;
			PlayerData playerData16 = nowPlayer;
			if (playerData16.currentMonth != 12)
			{
				int currentMonth = playerData16.currentMonth + 1;
				playerData16.currentMonth = currentMonth;
			}
			else
			{
				playerData16.currentMonth = 1;
				PlayerData playerData17 = nowPlayer;
				int currentYear = playerData17.currentYear + 1;
				playerData17.currentYear = currentYear;
			}
		}
		PlayerData playerData18 = nowPlayer;
		int daysSinceArinArrived = playerData18.daysSinceArinArrived + 1;
		playerData18.daysSinceArinArrived = daysSinceArinArrived;
		XwitterFeed.OnNewDay(nowPlayer);
		HStatus.OnNewDay(nowPlayer);
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 423 Invalid \"Jump target not found in method: 0x1803F2320\"");
		throw new NullReferenceException();
	}

	public void ScheduleNextArinVisit(int daysLater)
	{
		//IL_006d: Expected Obj, but got I4
		//IL_0080: Expected Obj, but got I4
		//IL_0173: Unknown result type (might be due to invalid IL or missing references)
		//IL_0178: Expected Obj, but got Unknown
		PlayerData playerData = nowPlayer;
		PlayerData playerData2 = nowPlayer;
		int nextArinVisitMonth = playerData.currentMonth;
		int num = playerData2.currentDay;
		if (daysLater > 0)
		{
			int num2 = playerData2.currentDay;
			int num3 = playerData.currentMonth;
			object obj = 0;
			bool flag2;
			do
			{
				num = num2 + 1;
				int[] daysInMonth = DaysInMonth;
				object obj2 = num3 - 1;
				if (num > daysInMonth[obj2])
				{
					int num4 = num3 + 1;
					bool flag = num3 == 12;
					num = 1;
					num3 = 1;
					if (!flag)
					{
						num = 1;
						num3 = num4;
					}
				}
				obj++;
				flag2 = (nint)obj < daysLater;
				nextArinVisitMonth = num3;
				num2 = num;
			}
			while (flag2);
		}
		PlayerData playerData3 = nowPlayer;
		playerData3.nextArinVisitMonth = nextArinVisitMonth;
		PlayerData playerData4 = nowPlayer;
		playerData4.nextArinVisitDay = num;
		XwitterFeed.OnVisitScheduled(nowPlayer, daysLater);
	}

	public void StartNewGame()
	{
		//IL_0014: Expected I4, but got I8
		PlayerData playerData = new PlayerData();
		nowPlayer = playerData;
		nowSlot = -1;
	}

	public DataManager()
	{
		PlayerData playerData = new PlayerData();
		nowPlayer = playerData;
	}
}

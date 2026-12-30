using System;
using System.IO;
using UnityEngine;
using WRMY.Lobby;

public class DataManager : MonoBehaviour
{
	public static DataManager instance;

	[Header("Font by langs")]
	[SerializeField]
	internal Font[] fonts;

	public PlayerData nowPlayer = new PlayerData();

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
			if (DemoBuild)
			{
				return true;
			}
			if (instance != null && instance.nowPlayer != null)
			{
				return instance.nowPlayer.isDemo;
			}
			return false;
		}
	}

	public static event Action OnLanguageChanged;

	public static void NotifyLanguageChanged()
	{
		OnLanguageChanged?.Invoke();
	}

	public Font GetFont(int language)
	{
		if (fonts != null && language >= 0 && language < fonts.Length)
		{
			return fonts[language];
		}
		return null;
	}

	public Font GetCurrentFont()
	{
		int language = PlayerPrefs.GetInt("Language", 1);
		return GetFont(language);
	}

	private void Awake()
	{
		if (!(instance == null))
		{
			UnityEngine.Object.Destroy(gameObject);
			return;
		}
		instance = this;
		base.transform.parent = null;
		UnityEngine.Object.DontDestroyOnLoad(gameObject);
		path = Application.persistentDataPath + "/";
	}

	public void SaveData()
	{
		PlayerData playerData = nowPlayer;
		playerData.lastSaveTime = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss");
		string contents = JsonUtility.ToJson(nowPlayer);
		File.WriteAllText(path + nowSlot.ToString(), contents);
	}

	public void AutoSave()
	{
		if (!SuppressAutoSave)
		{
			PlayerData playerData = nowPlayer;
			playerData.lastSaveTime = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss");
			string contents = JsonUtility.ToJson(nowPlayer);
			File.WriteAllText(path + nowSlot.ToString(), contents);
		}
	}

	public void LoadData()
	{
		string json = File.ReadAllText(path + nowSlot.ToString());
		nowPlayer = JsonUtility.FromJson<PlayerData>(json);
	}

	public PlayerData PeekSlot(int slot)
	{
		string file = path + slot.ToString();
		if (File.Exists(file))
		{
			string json = File.ReadAllText(file);
			return JsonUtility.FromJson<PlayerData>(json);
		}
		return null;
	}

	public void AdvanceGameDate()
	{
		PlayerData playerData = nowPlayer;
		playerData.receptionPlayedToday = false;
		playerData.receptionOrgasmCountToday = 0;
		playerData.receptionReputationDecreased = false;
		playerData.receptionFemaleRatioDecreased = false;
		playerData.receptionRoute1Failed = false;
		playerData.lobbyCustomersRolled = false;
		playerData.arinMassageLate = false;
		playerData.arinChatCountToday = 0;
		playerData.aloneDayNoticeShown = false;
		if (playerData.receptionRageDaysLeft > 0)
		{
			playerData.receptionRageDaysLeft--;
		}
		if (playerData.shopState != 0)
		{
			playerData.shopState = 0;
		}
		playerData.currentDay++;
		if (playerData.currentDay > DaysInMonth[playerData.currentMonth - 1])
		{
			playerData.currentDay = 1;
			if (playerData.currentMonth != 12)
			{
				playerData.currentMonth++;
			}
			else
			{
				playerData.currentMonth = 1;
				playerData.currentYear++;
			}
		}
		playerData.daysSinceArinArrived++;
		XwitterFeed.OnNewDay(nowPlayer);
		HStatus.OnNewDay(nowPlayer);
		AutoSave();
	}

	public void ScheduleNextArinVisit(int daysLater)
	{
		int month = nowPlayer.currentMonth;
		int day = nowPlayer.currentDay;
		if (daysLater > 0)
		{
			int i = 0;
			do
			{
				day++;
				if (day > DaysInMonth[month - 1])
				{
					day = 1;
					month = ((month == 12) ? 1 : (month + 1));
				}
				i++;
			}
			while (i < daysLater);
		}
		nowPlayer.nextArinVisitMonth = month;
		nowPlayer.nextArinVisitDay = day;
		XwitterFeed.OnVisitScheduled(nowPlayer, daysLater);
	}

	public void StartNewGame()
	{
		nowPlayer = new PlayerData();
		nowSlot = -1;
	}
}

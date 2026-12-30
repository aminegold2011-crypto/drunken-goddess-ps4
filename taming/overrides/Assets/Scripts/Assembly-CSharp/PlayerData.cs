using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;
using WRMY.Lobby;

public class PlayerData
{
	public string playerName = "";

	[Header("Time related")]
	public int currentYear = 1;

	public int currentMonth = 6;

	public int currentDay = 12;

	public int daysSinceArinArrived = 1;

	public int arinVisitCount = 1;

	public int nextArinVisitMonth = 6;

	public int nextArinVisitDay = 15;

	public bool nextVisitScheduledByMassage;

	public int lastMassageDay = -1;

	public float affectionAtLastMassage;

	public string lastMassageResult = "";

	public int rageOutCount;

	public bool towelCoveredBefore;

	public bool braShownBefore;

	public int visitDecayApplied;

	[SerializeField]
	private int _shopState;

	[Header("Demo")]
	public bool isDemo;

	[Header("Story")]
	public int currentChapter = 1;

	[Header("Massage Parlor")]
	public int shopLevel = 5;

	public bool seeThrough;

	[Header("Arin vars")]
	public float s;

	public float m;

	public int smChoice;

	public bool undressIntroSeen;

	public float affection;

	public int arinClothes = 1;

	[Header("Arin sensitivity")]
	public float boobsS;

	public float nipplesS;

	public float mouthS;

	public float pussyS;

	public float clitorisS;

	public float buttS;

	public float analS;

	public float totalS;

	[Header("Arin info")]
	public int age = 18;

	public bool leftBoobAD;

	public bool leftBoobND;

	public bool leftBoobNPN;

	public bool leftBoobNPA;

	public bool rightBoobAD;

	public bool rightBoobND;

	public bool rightBoobNPN;

	public bool rightBoobNPA;

	public bool womb;

	public bool analD;

	public bool pussyED;

	public bool pussyID;

	public bool pussyDN;

	public bool pussyDA;

	public int libidoLevel;

	public int masturbation = 12;

	public int lastMasturbationDay = -2;

	public int lastMasturbationPlace;

	public int lastMasturbationMethod;

	public int sexCount;

	public int orgasms = 3;

	public int creampieCount;

	public int oralCount;

	public int oralCumCount;

	public int cumSwallowing;

	public int analExperience;

	public int analCumCount;

	public int sexThoughtStage;

	public int liveEroCount;

	public int liveOrgasmCount;

	public int innerDesire1Stage;

	public int innerDesire2Stage;

	public int sexualFantasyStage;

	public List<int> unlockedFetishes;

	[Header("Reception Minigame")]
	public int receptionObedienceLevel;

	public int receptionObedienceExp;

	public bool receptionPlayedToday;

	public bool receptionIntroSeen;

	public int receptionPlayCount;

	public bool lobbyCustomersRolled;

	public bool[] lobbyCustomerSlots;

	public int lobbyArinSlot;

	public int receptionTimeOption;

	public int receptionOrgasmCountToday;

	public bool receptionReputationDecreased;

	public bool receptionFemaleRatioDecreased;

	public int receptionRageDaysLeft;

	public bool receptionRoute1Failed;

	public int receptionWorkProgress;

	public bool receptionWorkPenaltyPending;

	[Header("Locker Minigame")]
	public int lockerResult;

	public int lockerClearStage;

	public int lockerFoundDay;

	public int lockerPlayCount;

	public int lockerPlayedDay;

	public int lockerSkillLevel;

	public int lockerSkillCount;

	public bool lockerSkillOfferSeen;

	public int fertilityGoodMassages;

	public bool fertilityUnlocked;

	public bool fertilityNoticePending;

	public bool fertilityPageSeen;

	public int semenDay;

	public int semenCount;

	public int fertilityNightDay;

	public bool fertilityNightChecked;

	public bool fertilityNightSuccess;

	public List<string> eroUnlocked;

	public List<string> eroNoticePending;

	public int massageSessionCount;

	public int measureUpperMonth;

	public int measureUpperDate;

	public float measureUpperBoobs;

	public float measureUpperNipples;

	public int measureUpperNippleMasturbation;

	public int nippleMasturbationCount;

	public int analMasturbationCount;

	public int insertMasturbationCount;

	public int lastSexDay;

	public float vaginaDepthNormal;

	public float vaginaDepthAroused;

	public int hsVersion;

	public int hsSecurity;

	public int[] hsTouchCount;

	public int[] hsTouchMonth;

	public int[] hsTouchDay;

	public int[] hsTouchYear;

	public string[] hsTouchWhat;

	public int hsKissCount;

	public int hsDeepKissCount;

	public int hsKissYear;

	public string hsKissRecentWhat;

	public int hsKissRecentYear;

	public int hsKissRecentMonth;

	public int hsKissRecentDay;

	public string hsDeepKissFirstWhat;

	public int hsDeepKissFirstYear;

	public int hsDeepKissFirstMonth;

	public int hsDeepKissFirstDay;

	public string hsDeepKissRecentWhat;

	public int hsDeepKissRecentYear;

	public int hsDeepKissRecentMonth;

	public int hsDeepKissRecentDay;

	public int clitMasturbationCount;

	public int[] hsCumCount;

	public int[] hsCumMl;

	public List<int> lockerPantiesFound;

	public int lockerRoomDoneDay;

	public int arinCalledDay;

	public bool arinMassageLate;

	public int arinChatCountToday;

	public List<string> arinTalkSeen;

	public int arinPesterCount;

	public int arinPesterDay;

	public int arinWentHomeDay;

	public int arinReturnAfterFDay;

	public List<ChatState> chatStates;

	public bool aloneDayNoticeShown;

	public List<XwitterPost> xwitterPosts;

	public int xwitterSeenCount;

	public int xwitterMood;

	public int xwitterMoodVisitDay;

	public bool xwitterMoodSeen;

	public int lobbyPotBrokenDay;

	public bool lobbyPotBrokenOnce;

	public int xwitterFillerDay;

	public int danaLaundrySeenDay;

	public int danaLaundryTalkDay;

	public int danaLaundryCount;

	public int womenRoomBargedDay;

	public bool opening;

	[Header("Massage Progress")]
	public List<MassagePartProgress> massageParts;

	public List<PartNeglect> partNeglect;

	public List<ArinTolerance> arinTolerance;

	[Header("Tutorials")]
	public List<string> seenTutorials;

	public string lastSaveTime;

	public int shopState
	{
		get
		{
			return _shopState;
		}
		set
		{
			if (_shopState != value)
			{
				_shopState = value;
			}
		}
	}

	public float SMMax
	{
		get
		{
			if (smChoice == 0)
			{
				return 20f;
			}
			return 100f;
		}
	}

	public void AddS(float amount)
	{
		if (smChoice == 2)
		{
			return;
		}
		if (smChoice == 0)
		{
			bool flag = !(20f < s);
			float num = 20f;
			if (!flag)
			{
				num = s;
			}
			float num2 = s + amount;
			if (num2 > num)
			{
				num2 = num;
			}
			s = num2;
		}
		else
		{
			bool flag2 = !(100f < s);
			float num3 = 100f;
			if (!flag2)
			{
				num3 = s;
			}
			float num4 = s + amount;
			if (num4 > num3)
			{
				num4 = num3;
			}
			s = num4;
		}
	}

	public void AddM(float amount)
	{
		if (smChoice == 1)
		{
			return;
		}
		if (smChoice == 0)
		{
			bool flag = !(20f < m);
			float num = 20f;
			if (!flag)
			{
				num = m;
			}
			float num2 = m + amount;
			if (num2 > num)
			{
				num2 = num;
			}
			m = num2;
		}
		else
		{
			bool flag2 = !(100f < m);
			float num3 = 100f;
			if (!flag2)
			{
				num3 = m;
			}
			float num4 = m + amount;
			if (num4 > num3)
			{
				num4 = num3;
			}
			m = num4;
		}
	}

	public bool CanEnterReceptionToday()
	{
		return !receptionPlayedToday;
	}

	public PlayerData()
	{
		//IL_04d1: Expected I4, but got I8
		//IL_0522: Expected I4, but got I8
		//IL_0054: Expected I4, but got I8
		//IL_0084: Expected I4, but got I8
		//IL_009e: Expected I4, but got I8
		//IL_00ad: Expected I4, but got I8
		//IL_00f3: Expected I4, but got I8
		//IL_0367: Expected I4, but got I8
		//IL_03ad: Expected I4, but got I8
		//IL_03bc: Expected I4, but got I8
		//IL_03e1: Expected I4, but got I8
		List<int> list = new List<int>();
		unlockedFetishes = list;
		receptionObedienceLevel = 1;
		bool[] array = new bool[4];
		lobbyCustomerSlots = array;
		lobbyArinSlot = -1;
		receptionTimeOption = 1;
		receptionWorkProgress = 100;
		lockerClearStage = -1;
		lockerPlayedDay = -1;
		lockerSkillLevel = 1;
		semenDay = -1;
		fertilityNightDay = -1;
		List<string> list2 = new List<string>();
		eroUnlocked = list2;
		List<string> list3 = new List<string>();
		eroNoticePending = list3;
		lastSexDay = -1;
		hsSecurity = 1;
		hsTouchCount = new int[8] { 62000, 154, 35, 12, 41, 7, 0, 23 };
		hsTouchMonth = new int[8] { 4, 6, 6, 5, 6, 3, 0, 5 };
		hsTouchDay = new int[8] { 12, 10, 7, 28, 3, 2, 0, 30 };
		hsTouchYear = new int[8] { 1, 1, 1, 1, 1, 1, 1, 1 };
		hsTouchWhat = new string[8] { "handshake", "manager", "zipper", "stylist", "trainer", "member", "", "taping" };
		hsKissCount = 1;
		hsKissYear = 1;
		hsKissRecentWhat = "";
		hsKissRecentYear = 1;
		hsDeepKissFirstWhat = "";
		hsDeepKissFirstYear = 1;
		hsDeepKissRecentWhat = "";
		hsDeepKissRecentYear = 1;
		clitMasturbationCount = 3;
		int[] array2 = new int[4];
		hsCumCount = array2;
		int[] array3 = new int[4];
		hsCumMl = array3;
		List<int> list4 = new List<int>();
		lockerPantiesFound = list4;
		lockerRoomDoneDay = -1;
		List<string> list5 = new List<string>();
		arinTalkSeen = list5;
		arinPesterDay = -1;
		arinReturnAfterFDay = -1;
		List<ChatState> list6 = new List<ChatState>();
		chatStates = list6;
		List<XwitterPost> list7 = new List<XwitterPost>();
		xwitterPosts = list7;
		xwitterMoodVisitDay = -1;
		lobbyPotBrokenDay = -1;
		xwitterFillerDay = 8;
		danaLaundrySeenDay = -1;
		womenRoomBargedDay = -1;
		opening = true;
		List<MassagePartProgress> list8 = new List<MassagePartProgress>();
		massageParts = list8;
		List<PartNeglect> list9 = new List<PartNeglect>();
		partNeglect = list9;
		List<ArinTolerance> list10 = new List<ArinTolerance>();
		arinTolerance = list10;
		List<string> list11 = new List<string>();
		seenTutorials = list11;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
	}
}

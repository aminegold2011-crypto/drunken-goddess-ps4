using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using WRMY.Lobby;

public class ConfirmWindowManager : MonoBehaviour
{
	[Header("Related Objects")]
	public GameObject confirmWindow;

	public Button xButton;

	public Button oButton;

	public Text confirmText;

	private UnityAction currentOAction;

	private UnityAction currentXAction;

	[Header("Other Script References")]
	[SerializeField]
	private FadeInOut fadeInOut;

	[SerializeField]
	private LobbyUIManager lobbyUIManager;

	[SerializeField]
	private MapManager mapManager;

	private void SetButtons(UnityAction onO, UnityAction onX)
	{
		if (currentOAction != null)
		{
			oButton.onClick.RemoveListener(currentOAction);
		}
		if (currentXAction != null)
		{
			xButton.onClick.RemoveListener(currentXAction);
		}
		currentOAction = onO;
		currentXAction = onX;
		oButton.onClick.AddListener(currentOAction);
		xButton.onClick.AddListener(currentXAction);
	}

	public static string ConfirmText(string key)
	{
		string text = UIText.Get(key);
		string key2 = key + ".note";
		string text2 = UIText.Get(key2);
		return text + "\n<size=22><color=#9b4409>" + text2 + "</color></size>";
	}

	public void ShowGoHomeConfirm()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		// IL-loss reconstruction (HYPOTHESIS): recovered ISIL load was replaced by
		// Cpp2IL with an il2cpp_value_box marker feeding Debug.Log(object). The next
		// real load in the same method is PlayerData::_shopState, so this is
		// Debug.Log(nowPlayer._shopState) boxed to object. Debug-only output.
		Debug.Log(nowPlayer._shopState);
		bool flag = nowPlayer._shopState != 0;
		string key = "ui.confirm.go_home";
		if (!flag)
		{
			key = "ui.confirm.close_shop";
		}
		string text = ConfirmText(key);
		confirmWindow.SetActive(true);
		confirmText.text = text;
		// IL reconstruction (helper agent-6, see reports/helpers/tam10-agent-6.md):
		// Cpp2IL's recovered IL for this method hoisted the b__11_2 delegate above
		// the branch and dropped the ldftn operand of the other branch (local 16
		// is a native int that is never assigned, and b__11_1/b__11_3 are never
		// referenced). The four compiler-generated lambda bodies survive intact in
		// the recovered DLL:
		//   b__11_0 = CloseShopForToday body (shopState = 1, close window)
		//   b__11_1 = close window
		//   b__11_2 = GoHome body (schedule visit, fade to Scenes/DateSkip)
		//   b__11_3 = close window
		// Roslyn numbers lambdas in lexical source order, matching a two-branch
		// if/else on (_shopState == 0): (b__11_0, b__11_1) for the
		// "ui.confirm.close_shop" dialog ("Close the shop for today?") and
		// (b__11_2, b__11_3) for "ui.confirm.go_home" ("Head home? Days pass
		// until the next visit"). Lobby.unity wires oButton = GameObject "O"
		// (confirm) and xButton = GameObject "X" (cancel).
		UnityAction onO;
		UnityAction onX;
		if (nowPlayer._shopState == 0)
		{
			onO = _003CShowGoHomeConfirm_003Eb__11_0;
			onX = _003CShowGoHomeConfirm_003Eb__11_1;
		}
		else
		{
			onO = _003CShowGoHomeConfirm_003Eb__11_2;
			onX = _003CShowGoHomeConfirm_003Eb__11_3;
		}
		SetButtons(onO, onX);
	}

	public void ShowMaintainConfirm()
	{
		confirmWindow.SetActive(true);
		string text = ConfirmText("ui.confirm.maintain");
		confirmText.text = text;
		UnityAction onO = delegate
		{
			confirmWindow.SetActive(false);
			// Recovered IL b__12_0 constructs Action(mapManager, MapManager::<EnterNightMode>b__81_0)
			// (the native build inlined MapManager.EnterNightMode into this lambda; raw newpass7
			// showed the inlined onBlack body and a lost FadeInOut receiver). Calling the public
			// method is the exact source-level equivalent and uses MapManager's own fadeInOut.
			mapManager.EnterNightMode();
		};
		UnityAction onX = delegate
		{
			confirmWindow.SetActive(false);
		};
		SetButtons(onO, onX);
	}

	public void GoHome()
	{
		confirmWindow.SetActive(false);
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (!nowPlayer.nextVisitScheduledByMassage)
		{
			DataManager.instance.ScheduleNextArinVisit(10);
		}
		nowPlayer.nextVisitScheduledByMassage = false;
		fadeInOut.FadeOutAndLoadScene("Scenes/DateSkip");
	}

	public void CloseShopForToday()
	{
		DataManager instance = DataManager.instance;
		instance.nowPlayer.shopState = 1;
		confirmWindow.SetActive(false);
	}

	public void ShowGoTitleConfirm()
	{
		string text = ConfirmText("ui.confirm.go_title");
		confirmWindow.SetActive(true);
		confirmText.text = text;
		UnityAction onO = delegate
		{
			fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu");
		};
		UnityAction onX = delegate
		{
			confirmWindow.SetActive(false);
		};
		SetButtons(onO, onX);
	}

	public void GoToTitle()
	{
		fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu");
	}

	[CompilerGenerated]
	private void _003CShowGoHomeConfirm_003Eb__11_0()
	{
		DataManager instance = DataManager.instance;
		instance.nowPlayer.shopState = 1;
		confirmWindow.SetActive(false);
	}

	[CompilerGenerated]
	private void _003CShowGoHomeConfirm_003Eb__11_1()
	{
		confirmWindow.SetActive(false);
	}

	[CompilerGenerated]
	private void _003CShowGoHomeConfirm_003Eb__11_2()
	{
		confirmWindow.SetActive(false);
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (!nowPlayer.nextVisitScheduledByMassage)
		{
			DataManager.instance.ScheduleNextArinVisit(10);
		}
		nowPlayer.nextVisitScheduledByMassage = false;
		fadeInOut.FadeOutAndLoadScene("Scenes/DateSkip");
	}

	[CompilerGenerated]
	private void _003CShowGoHomeConfirm_003Eb__11_3()
	{
		confirmWindow.SetActive(false);
	}
}

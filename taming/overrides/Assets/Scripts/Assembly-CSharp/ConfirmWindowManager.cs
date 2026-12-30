using System;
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
		Debug.Log(nowPlayer.shopState);
		bool flag = nowPlayer.shopState != 0;
		string key = "ui.confirm.go_home";
		if (!flag)
		{
			key = "ui.confirm.close_shop";
		}
		string text = ConfirmText(key);
		confirmWindow.SetActive(value: true);
		confirmText.text = text;
		UnityAction onO = delegate
		{
			confirmWindow.SetActive(value: false);
			DataManager instance2 = DataManager.instance;
			PlayerData nowPlayer2 = instance2.nowPlayer;
			if (!nowPlayer2.nextVisitScheduledByMassage)
			{
				DataManager.instance.ScheduleNextArinVisit(10);
			}
			nowPlayer2.nextVisitScheduledByMassage = false;
			fadeInOut.FadeOutAndLoadScene("Scenes/DateSkip");
		};
		UnityAction onX;
		if (nowPlayer.shopState == 0)
		{
			onX = delegate
			{
				DataManager.instance.nowPlayer.shopState = 1;
				confirmWindow.SetActive(value: false);
			};
		}
		else
		{
			onX = delegate
			{
				confirmWindow.SetActive(value: false);
			};
		}
		SetButtons(onO, onX);
	}

	public void ShowMaintainConfirm()
	{
		confirmWindow.SetActive(value: true);
		string text = ConfirmText("ui.confirm.maintain");
		confirmText.text = text;
		UnityAction onO = delegate
		{
			confirmWindow.SetActive(value: false);
			mapManager.EnterNightMode();
		};
		UnityAction onX = delegate
		{
			confirmWindow.SetActive(value: false);
		};
		SetButtons(onO, onX);
	}

	public void GoHome()
	{
		confirmWindow.SetActive(value: false);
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
		confirmWindow.SetActive(value: false);
	}

	public void ShowGoTitleConfirm()
	{
		string text = ConfirmText("ui.confirm.go_title");
		confirmWindow.SetActive(value: true);
		confirmText.text = text;
		UnityAction onO = delegate
		{
			fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu");
		};
		UnityAction onX = delegate
		{
			confirmWindow.SetActive(value: false);
		};
		SetButtons(onO, onX);
	}

	public void GoToTitle()
	{
		fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu");
	}
}

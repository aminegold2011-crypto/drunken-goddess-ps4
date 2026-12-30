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
		UnityAction onO = delegate
		{
			confirmWindow.SetActive(false);
			DataManager instance2 = DataManager.instance;
			PlayerData nowPlayer2 = instance2.nowPlayer;
			if (!nowPlayer2.nextVisitScheduledByMassage)
			{
				DataManager.instance.ScheduleNextArinVisit(10);
			}
			nowPlayer2.nextVisitScheduledByMassage = false;
			fadeInOut.FadeOutAndLoadScene("Scenes/DateSkip");
		};
		// IL reconstruction: the four cached lambdas b__11_0..b__11_3 exist in the
		// recovered DLL. Cpp2IL corrupted the two delegate constructions
		// (new UnityAction(this, default(IntPtr)) and a .ctor on the wrong local),
		// but branch polarity is intact: loc12 = (_shopState == 0); brtrue -> the
		// branch that references b__11_0. b__11_2 is the O (GoHome) lambda.
		UnityAction onX;
		if (nowPlayer._shopState == 0)
		{
			onX = _003CShowGoHomeConfirm_003Eb__11_0;
		}
		else
		{
			onX = _003CShowGoHomeConfirm_003Eb__11_1;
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
			Action onBlack = delegate
			{
				DataManager instance = DataManager.instance;
				instance.nowPlayer.shopState = 2;
				mapManager.SetLobbyForClosed();
				mapManager.RefreshAfterMassageButtons();
				Vector2 position = default(Vector2);
				int bGMByPosition = mapManager.GetBGMByPosition(position);
				if (bGMByPosition >= 0 && !mapManager.IsPlayingBGM(bGMByPosition))
				{
					mapManager.soundManager.PlayBGM(bGMByPosition);
				}
				if (ArinLobbyFlow.Instance != null)
				{
					ArinLobbyFlow.Instance.RefreshPlacement();
				}
				TimeSlotCard.Show();
			};
			// Cpp2IL lost the receiver field load ([v74 @ rbx_v3+200]) and emitted
			// ((FadeInOut)0).FadeThrough(onBlack); recovered field is fadeInOut.
			// The callback body is byte-for-byte the same as MapManager.EnterNightMode's
			// onBlack lambda (MapManager.cs), whose IL target this delegate names.
			fadeInOut.FadeThrough(onBlack);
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
}

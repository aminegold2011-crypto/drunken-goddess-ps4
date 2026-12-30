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
			Button button = oButton;
			button.onClick.RemoveListener(currentOAction);
		}
		if (currentXAction != null)
		{
			Button button2 = xButton;
			button2.onClick.RemoveListener(currentXAction);
		}
		currentOAction = onO;
		currentXAction = onX;
		Button button3 = oButton;
		button3.onClick.AddListener(currentOAction);
		Button button4 = xButton;
		button4.onClick.AddListener(currentXAction);
	}

	public static string ConfirmText(string key)
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67E0]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		string text = UIText.Get(key);
		string key2 = key + ".note";
		string text2 = UIText.Get(key2);
		return text + "\n<size=22><color=#9b4409>" + text2 + "</color></size>";
	}

	public unsafe void ShowGoHomeConfirm()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object message = default;
		Debug.Log(message);
		bool flag = nowPlayer._shopState != 0;
		string key = "ui.confirm.go_home";
		if (!flag)
		{
			key = "ui.confirm.close_shop";
		}
		string text = ConfirmText(key);
		confirmWindow.SetActive(value: true);
		confirmText.text = text;
		UnityAction unityAction = () =>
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
		if (nowPlayer._shopState != 0)
		{
			nint method = default;
			UnityAction unityAction2 = new UnityAction(this, method);
			method = 0;
			onX = unityAction2;
		}
		else
		{
			unityAction._002Ector(this, (nint)__ldftn(ConfirmWindowManager._003CShowGoHomeConfirm_003Eb__11_0));
			UnityAction unityAction2 = null;
			nint method = 0;
			onX = unityAction2;
		}
		SetButtons(unityAction, onX);
	}

	public void ShowMaintainConfirm()
	{
		confirmWindow.SetActive(value: true);
		string text = ConfirmText("ui.confirm.maintain");
		confirmText.text = text;
		UnityAction onO = () =>
		{
			//IL_0039: Expected Obj, but got I
			confirmWindow.SetActive(value: false);
			object obj = mapManager;
			Action onBlack = () =>
			{
				DataManager instance = DataManager.instance;
				instance.nowPlayer.shopState = 2;
				mapManager.SetLobbyForClosed();
				mapManager.RefreshAfterMassageButtons();
				Vector2 position = default;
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
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v74 @ rbx_v3 (System.Object)+200]");
			((FadeInOut)0).FadeThrough(onBlack);
		};
		UnityAction onX = () =>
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
		UnityAction onO = () =>
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67E6]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu");
		};
		UnityAction onX = () =>
		{
			confirmWindow.SetActive(value: false);
		};
		SetButtons(onO, onX);
	}

	public void GoToTitle()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67E6]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu");
	}

	[CompilerGenerated]
	private void _003CShowGoHomeConfirm_003Eb__11_0()
	{
		DataManager instance = DataManager.instance;
		instance.nowPlayer.shopState = 1;
		confirmWindow.SetActive(value: false);
	}
}

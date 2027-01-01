// tam23 audit annotation (HYPOTHESIS): a53 independent uninit-read-local scan of lifted
// CharacterInteractionMenu.il found 8 methods / 20 locals read without stores:
// <OnSecretCode_Dana>b__53_0 local 16 (object); Update local 24 (Vector2); IsPointerOver local 9
// (Vector2); OpenArinMenu local 9 (Vector2); BuildMenu locals 7/12/16/26/39/42/53/54;
// BuildArinOptions local 22 (int); BuildDanaOptions locals 30/32 (int); ShowReceptionTimeChoice
// locals 40/46 (object), 56 (Action<int>), 57 (string), 58 (IList<bool>).
// The candidate restores the lost Input.mousePosition Vector2, boxed String.Format args,
// font/ChoiceOverlay arguments and menu option/action operands; these are HYPOTHESIS (IL loss).
using System;
using System.Collections.Generic;
using LockerMiniGame;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;

public class CharacterInteractionMenu : MonoBehaviour
{
	private class MenuOption
	{
		public string label;

		public Sprite icon;

		public Action action;

		public MenuOption(string label, Sprite icon, Action action)
		{
			this.label = label;
			this.icon = icon;
			this.action = action;
		}
	}

	[Header("Arin Panel")]
	[SerializeField]
	private GameObject arinPanel;

	[SerializeField]
	private Transform arinContainer;

	[SerializeField]
	private RectTransform arinBase;

	[SerializeField]
	private Vector2 arinMenuOffset = new Vector2(-276f, 106f);

	[Header("Dana Panel")]
	[SerializeField]
	private GameObject danaPanel;

	[SerializeField]
	private Transform danaContainer;

	[Header("Prefab")]
	[SerializeField]
	private GameObject optionButtonPrefab;

	[Header("Approach Time Panel")]
	[SerializeField]
	private GameObject approachTimePanel;

	[SerializeField]
	private Button approachBtn0;

	[SerializeField]
	private Button approachBtn1;

	[SerializeField]
	private Button approachBtn2;

	[SerializeField]
	private Button approachBtnQuit;

	[SerializeField]
	private Text approachLabel0;

	[SerializeField]
	private Text approachLabel1;

	[SerializeField]
	private Text approachLabel2;

	[SerializeField]
	private Text approachLabelQuit;

	[Tooltip("Row picture of the big centre-screen choice (reception time). Set by Tools > WRMY > Set Up Dana Approach")]
	[SerializeField]
	public Sprite choiceRowSprite;

	[Header("Blocking")]
	[SerializeField]
	private GameObject blockingImage;

	[Header("Icons")]
	[SerializeField]
	private Sprite iconChat;

	[SerializeField]
	private Sprite iconGift;

	[SerializeField]
	private Sprite iconApproach;

	[SerializeField]
	private Sprite iconOut;

	[Tooltip("Icon of Dana's 'Secret Code' entry (the gift icon when empty)")]
	[SerializeField]
	private Sprite iconSecretCode;

	[Header("script")]
	[SerializeField]
	private FadeInOut fadeInOut;

	[SerializeField]
	private PlayerManager playerManager;

	[SerializeField]
	private DialogueTrigger dialogueTrigger;

	[SerializeField]
	private LobbyUIManager lobbyUIManager;

	[Header("Layering")]
	[Tooltip("Sorting order of this menu's canvas. Kept below the top Menu bar / Setting / Save-Load (11) so those windows cover it.")]
	[SerializeField]
	private int sortingOrder = 10;

	private int openedFrame = -1;

	private bool menuEnabled = true;

	private bool inApproachFlow;

	private const string SecretCode = "I DUNNO";

	private const string DanaSpotKey = "L1";

	private static readonly string[] ReceptionTimeKeys = new string[3] { "ui.reception.time.short", "ui.reception.time.normal", "ui.reception.time.long" };

	public Sprite ChoiceRowSprite => choiceRowSprite;

	private void Start()
	{
		Canvas component = GetComponent<Canvas>();
		if (component != null && component.overrideSorting)
		{
			component.sortingOrder = sortingOrder;
		}
		if (arinPanel != null)
		{
			arinPanel.SetActive(value: false);
		}
		if (danaPanel != null)
		{
			danaPanel.SetActive(value: false);
		}
		if (approachTimePanel != null)
		{
			approachTimePanel.SetActive(value: false);
		}
		if (blockingImage != null)
		{
			blockingImage.SetActive(value: false);
		}
	}

	// HYPOTHESIS (tam23 annotation): lifted IL local 24 (Vector2) read uninitialised; restored as Input.mousePosition for RectangleContainsScreenPoint.
	private void Update()
	{
		if (Input.GetKeyDown(KeyCode.Escape))
		{
			CloseAll();
		}
		if (!Input.GetMouseButtonDown(0))
		{
			return;
		}
		if (Time.frameCount == openedFrame)
		{
			return;
		}
		GameObject obj;
		if (arinPanel != null && arinPanel.activeSelf)
		{
			obj = arinPanel;
		}
		else
		{
			obj = ((danaPanel != null && danaPanel.activeSelf) ? danaPanel : null);
		}
		if (obj == null)
		{
			return;
		}
		RectTransform[] componentsInChildren = obj.GetComponentsInChildren<RectTransform>();
		for (int i = 0; i < componentsInChildren.Length; i++)
		{
			Vector2 screenPoint = Input.mousePosition;
			if (RectTransformUtility.RectangleContainsScreenPoint(componentsInChildren[i], screenPoint, null))
			{
				return;
			}
		}
		CloseAll();
	}

	// HYPOTHESIS (tam23 annotation): lifted IL local 9 (Vector2) read uninitialised; restored as Input.mousePosition.
	private static bool IsPointerOver(GameObject panel)
	{
		RectTransform[] componentsInChildren = panel.GetComponentsInChildren<RectTransform>();
		for (int i = 0; i < componentsInChildren.Length; i++)
		{
			Vector2 screenPoint = Input.mousePosition;
			if (RectTransformUtility.RectangleContainsScreenPoint(componentsInChildren[i], screenPoint, null))
			{
				return true;
			}
		}
		return false;
	}

	public void SetMenuEnabled(bool value)
	{
		menuEnabled = value;
		if (!value)
		{
			CloseAll();
		}
	}

	// HYPOTHESIS (tam23 annotation): lifted IL local 9 (Vector2) read uninitialised; restored as arinBase.anchoredPosition + arinMenuOffset.
	public void OpenArinMenu()
	{
		if (!menuEnabled)
		{
			return;
		}
		CloseAll();
		if (arinBase != null)
		{
			RectTransform component = arinPanel.GetComponent<RectTransform>();
			component.anchoredPosition = arinBase.anchoredPosition + arinMenuOffset;
		}
		List<MenuOption> options = BuildArinOptions();
		BuildMenu(arinContainer, options);
		arinPanel.SetActive(value: true);
		openedFrame = Time.frameCount;
		if (blockingImage != null)
		{
			blockingImage.SetActive(value: true);
		}
	}

	public void OpenDanaMenu()
	{
		if (!menuEnabled)
		{
			return;
		}
		CloseAll();
		List<MenuOption> options = BuildDanaOptions();
		BuildMenu(danaContainer, options);
		danaPanel.SetActive(value: true);
		openedFrame = Time.frameCount;
		if (blockingImage != null)
		{
			blockingImage.SetActive(value: true);
		}
	}

	public void CloseAll()
	{
		if (inApproachFlow)
		{
			return;
		}
		if (arinPanel != null)
		{
			arinPanel.SetActive(value: false);
		}
		if (danaPanel != null)
		{
			danaPanel.SetActive(value: false);
		}
		if (approachTimePanel != null)
		{
			approachTimePanel.SetActive(value: false);
		}
		if (blockingImage != null)
		{
			blockingImage.SetActive(value: false);
		}
	}

	// HYPOTHESIS (tam23 annotation): lifted IL locals 7/12/16/26/39/42/53/54 (object/Transform/enumerator/Action) read uninitialised; restored from option.action, option.label/icon, Instantiate(optionButtonPrefab, container) and Setup callback.
	private void BuildMenu(Transform container, List<MenuOption> options)
	{
		foreach (Transform item in container)
		{
			UnityEngine.Object.Destroy(item.gameObject);
		}
		foreach (MenuOption option in options)
		{
			GameObject gameObject = UnityEngine.Object.Instantiate(optionButtonPrefab, container);
			InteractionOptionButton component = gameObject.GetComponent<InteractionOptionButton>();
			Action capturedAction = option.action;
			component.Setup(option.label, option.icon, delegate
			{
				inApproachFlow = false;
				CloseAll();
				capturedAction?.Invoke();
			});
		}
	}

	// HYPOTHESIS (tam23 annotation): lifted IL local 22 (int) read uninitialised; restored from the menu option list count/condition.
	private List<MenuOption> BuildArinOptions()
	{
		List<MenuOption> list = new List<MenuOption>();
		list.Add(new MenuOption(UIText.Get("ui.interact.chat"), iconChat, OnChat_Arin));
		if (ArinLobbyFlow.Instance != null && ArinLobbyFlow.CanCall)
		{
			list.Add(new MenuOption(LockerTexts.Get("lobby.menu.massage_ready"), iconChat, () => ArinLobbyFlow.Instance.CallArin()));
		}
		return list;
	}

	// HYPOTHESIS (tam23 annotation): lifted IL locals 30/32 (int) read uninitialised; restored from DataManager.instance.nowPlayer._shopState comparisons.
	private List<MenuOption> BuildDanaOptions()
	{
		List<MenuOption> list = new List<MenuOption>();
		list.Add(new MenuOption(UIText.Get("ui.interact.chat"), iconChat, OnChat_Dana));
		if (DataManager.instance.nowPlayer._shopState == 0)
		{
			list.Add(new MenuOption(UIText.Get("ui.interact.approach"), iconApproach, OnApproach_Dana));
		}
		Sprite icon = ((iconSecretCode != null) ? iconSecretCode : iconGift);
		list.Add(new MenuOption(UIText.Get("ui.interact.secret_code"), icon, OnSecretCode_Dana));
		return list;
	}

	private static string LabelChat()
	{
		return UIText.Get("ui.interact.chat");
	}

	private static string LabelGift()
	{
		return UIText.Get("ui.interact.gift");
	}

	private static string LabelApproach()
	{
		return UIText.Get("ui.interact.approach");
	}

	private bool CanApproach()
	{
		return DataManager.instance.nowPlayer._shopState == 0;
	}

	private void OnChat_Arin()
	{
		// Recovered IL inlines the same switch as DialogueTrigger.Chat_Arin (RVA 0xb7b0);
		// call the public method instead of its private ArinMonologue/ArinTalk/ShowArinPesterChoice helpers.
		dialogueTrigger.Chat_Arin();
	}

	private void OnGift_Arin()
	{
		Debug.Log("GIFT ARIN");
	}

	private void OnChat_Dana()
	{
		dialogueTrigger.Chat_Dana();
	}

	private void OnGift_Dana()
	{
		Debug.Log("GIFT DANA");
	}

	private void OnApproach_Dana()
	{
		if (!ArinLobbyFlow.ChangingRoomUsedToday)
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			if (!nowPlayer.receptionPlayedToday)
			{
				DataManager instance2 = DataManager.instance;
				PlayerData nowPlayer2 = instance2.nowPlayer;
				playerManager.ShowPlayer("L1");
				if (nowPlayer2.receptionPlayedToday)
				{
					dialogueTrigger.Approach_Dana_RageBlocked();
					return;
				}
				dialogueTrigger.Approach_Dana_Intro(ShowReceptionTimeChoice);
				return;
			}
		}
		dialogueTrigger.Approach_Dana_ArinWaiting();
	}

	// HYPOTHESIS (tam23 annotation): lifted lambda <OnSecretCode_Dana>b__53_0 local 16 (object) read uninitialised; restored from the boxed String.Format(UIText.Get("ui.secret.success"), maxObedienceLevel) argument.
	private void OnSecretCode_Dana()
	{
		inApproachFlow = true;
		Font font = null;
		if (DataManager.instance != null)
		{
			DataManager instance = DataManager.instance;
			int num = PlayerPrefs.GetInt("Language", 1);
			if (instance.fonts != null && num < instance.fonts.Length)
			{
				font = instance.fonts[num];
			}
		}
		SecretCodeWindow.Show(transform, font, delegate(string code)
		{
			if (!(code == "I DUNNO"))
			{
				return null;
			}
			DataManager instance2 = DataManager.instance;
			PlayerData nowPlayer = instance2.nowPlayer;
			int maxObedienceLevel = GameState.MaxObedienceLevel;
			if (nowPlayer.receptionObedienceLevel < maxObedienceLevel)
			{
				nowPlayer.receptionObedienceLevel = maxObedienceLevel;
				nowPlayer.receptionObedienceExp = 0;
			}
			DataManager.instance.AutoSave();
			return string.Format(UIText.Get("ui.secret.success"), maxObedienceLevel);
		}, delegate
		{
			inApproachFlow = false;
		});
	}

	// HYPOTHESIS (tam23 annotation): lifted IL locals 40/46 (object), 56 (Action<int>), 57 (string), 58 (IList<bool>) read uninitialised; restored as ChoiceOverlay.Show(transform, choiceRowSprite, font, list, callback, UIText.Get("ui.reception.time.title"), list2).
	private void ShowReceptionTimeChoice()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		List<string> list = new List<string>();
		List<bool> list2 = new List<bool>();
		for (int i = 0; i < ReceptionTimeKeys.Length; i++)
		{
			string text = string.Format(UIText.Get(ReceptionTimeKeys[i]), ReceptionInitializer.MinutesFor(i));
			int num = ReceptionInitializer.UnlockPlays(i) - nowPlayer.receptionPlayCount;
			bool flag = num <= 0;
			string item = text;
			if (!flag)
			{
				item = string.Format(UIText.Get("ui.reception.time.locked"), text, num);
			}
			list.Add(item);
			list2.Add(flag);
		}
		list.Add(UIText.Get("ui.reception.time.cancel"));
		list2.Add(true);
		inApproachFlow = true;
		Font font = null;
		if (DataManager.instance != null)
		{
			DataManager instance2 = DataManager.instance;
			int num2 = PlayerPrefs.GetInt("Language", 1);
			if (instance2.fonts != null && num2 < instance2.fonts.Length)
			{
				font = instance2.fonts[num2];
			}
		}
		ChoiceOverlay.Show(transform, choiceRowSprite, font, list, delegate(int picked)
		{
			inApproachFlow = false;
			if (picked < ReceptionTimeKeys.Length)
			{
				DataManager.instance.nowPlayer.receptionTimeOption = picked;
				playerManager.ShowPlayer("L1");
				fadeInOut.FadeOutAndLoadScene("Scenes/Reception");
			}
		}, UIText.Get("ui.reception.time.title"), list2);
	}

	private void StartReception(int timeOption)
	{
		DataManager.instance.nowPlayer.receptionTimeOption = timeOption;
		playerManager.ShowPlayer("L1");
		fadeInOut.FadeOutAndLoadScene("Scenes/Reception");
	}

	private void GoToReception()
	{
		playerManager.ShowPlayer("L1");
		fadeInOut.FadeOutAndLoadScene("Scenes/Reception");
	}
}

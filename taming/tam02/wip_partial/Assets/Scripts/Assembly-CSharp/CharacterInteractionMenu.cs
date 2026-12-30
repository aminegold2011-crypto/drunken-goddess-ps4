using System;
using System.Collections;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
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

	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static Action _003C_003E9__41_0;

		public static Func<string, string> _003C_003E9__53_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal void _003CBuildArinOptions_003Eb__41_0()
		{
			ArinLobbyFlow.Instance.CallArin();
		}

		internal string _003COnSecretCode_Dana_003Eb__53_0(string code)
		{
			if (!(code == "I DUNNO"))
			{
				return null;
			}
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer = instance.nowPlayer;
				int maxObedienceLevel = GameState.MaxObedienceLevel;
				if (instance.nowPlayer != null)
				{
					if (nowPlayer.receptionObedienceLevel < maxObedienceLevel)
					{
						nowPlayer.receptionObedienceLevel = maxObedienceLevel;
						nowPlayer.receptionObedienceExp = 0;
					}
					DataManager.instance.AutoSave();
					string format = UIText.Get("ui.secret.success");
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg = default;
					return string.Format(format, arg);
				}
			}
			return (string)(object)new NullReferenceException();
		}
	}

	[CompilerGenerated]
	private sealed class _003C_003Ec__DisplayClass40_0
	{
		public Action capturedAction;

		public CharacterInteractionMenu _003C_003E4__this;

		internal void _003CBuildMenu_003Eb__0()
		{
			CharacterInteractionMenu characterInteractionMenu = _003C_003E4__this;
			characterInteractionMenu.inApproachFlow = false;
			_003C_003E4__this.CloseAll();
			Action action = capturedAction;
			if (capturedAction != null)
			{
				IntPtr invoke_impl = ((Delegate)action).invoke_impl;
				IntPtr method = ((Delegate)action).method;
				IntPtr method_code = ((Delegate)action).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v75 @ rax_v4 (System.IntPtr) (should have been resolved before IL gen)");
			}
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
	private Vector2 arinMenuOffset = (Vector2)3280601088L;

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
	private Sprite choiceRowSprite;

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
	private int sortingOrder;

	private int openedFrame;

	private bool menuEnabled;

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

	private void Update()
	{
		//IL_01c4: Unknown result type (might be due to invalid IL or missing references)
		//IL_01c9: Expected Obj, but got Unknown
		if (Input.GetKeyDown(KeyCode.Escape))
		{
			CloseAll();
		}
		if (!Input.GetMouseButtonDown(0))
		{
			return;
		}
		int frameCount = Time.frameCount;
		if (frameCount == openedFrame)
		{
			return;
		}
		UnityEngine.Object obj;
		if (arinPanel != null && arinPanel.activeSelf)
		{
			obj = arinPanel;
		}
		else
		{
			obj = ((!(danaPanel != null) || !danaPanel.activeSelf) ? null : danaPanel);
		}
		if (!(obj != null))
		{
			return;
		}
		RectTransform[] componentsInChildren = ((GameObject)obj).GetComponentsInChildren<RectTransform>();
		UnityEngine.Object obj2 = null;
		UnityEngine.Object obj3 = null;
		Vector2 screenPoint = default;
		while (true)
		{
			if ((nint)obj3 < componentsInChildren.Length)
			{
				Vector3 mousePosition = Input.mousePosition;
				if (!RectTransformUtility.RectangleContainsScreenPoint(componentsInChildren[(object)obj2], screenPoint, null))
				{
					obj2 = (UnityEngine.Object)(obj2 + 1);
					obj3 = obj2;
					continue;
				}
				break;
			}
			CloseAll();
			break;
		}
	}

	private static bool IsPointerOver(GameObject panel)
	{
		//IL_0020: Expected Obj, but got I4
		//IL_0029: Expected Obj, but got I4
		//IL_00cb: Expected I4, but got Obj
		//IL_008f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0094: Expected Obj, but got Unknown
		RectTransform[] componentsInChildren = panel.GetComponentsInChildren<RectTransform>();
		object obj = 0;
		object obj2 = 0;
		Vector2 screenPoint = default;
		while (true)
		{
			if ((nint)obj < componentsInChildren.Length)
			{
				if ((nint)obj2 >= componentsInChildren.Length)
				{
					break;
				}
				Vector3 mousePosition = Input.mousePosition;
				if (!RectTransformUtility.RectangleContainsScreenPoint(componentsInChildren[obj2], screenPoint, null))
				{
					obj2++;
					obj = obj2;
					continue;
				}
				return true;
			}
			return false;
		}
		IndexOutOfRangeException ex = new IndexOutOfRangeException();
		return (byte)(int)ex != 0;
	}

	public void SetMenuEnabled(bool value)
	{
		menuEnabled = value;
		if (!value)
		{
			CloseAll();
		}
	}

	public void OpenArinMenu()
	{
		if (menuEnabled)
		{
			CloseAll();
			if (arinBase != null)
			{
				RectTransform component = arinPanel.GetComponent<RectTransform>();
				Vector2 anchoredPosition = arinBase.anchoredPosition;
				Vector2 anchoredPosition2 = default;
				component.anchoredPosition = anchoredPosition2;
			}
			List<MenuOption> options = BuildArinOptions();
			BuildMenu(arinContainer, options);
			arinPanel.SetActive(value: true);
			int frameCount = Time.frameCount;
			openedFrame = frameCount;
			if (blockingImage != null)
			{
				blockingImage.SetActive(value: true);
			}
		}
	}

	public void OpenDanaMenu()
	{
		if (menuEnabled)
		{
			CloseAll();
			List<MenuOption> options = BuildDanaOptions();
			BuildMenu(danaContainer, options);
			danaPanel.SetActive(value: true);
			int frameCount = Time.frameCount;
			openedFrame = frameCount;
			if (blockingImage != null)
			{
				blockingImage.SetActive(value: true);
			}
		}
	}

	public void CloseAll()
	{
		if (!inApproachFlow)
		{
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
	}

	private unsafe void BuildMenu(Transform container, List<MenuOption> options)
	{
		//IL_01ff: Expected Obj, but got Ref
		//IL_021b: Expected Obj, but got Ref
		//IL_00f3: Expected Obj, but got I4
		//IL_041c: Expected I, but got Obj
		//IL_00a0: Expected Obj, but got I
		//IL_00a9: Expected Obj, but got I4
		//IL_015e: Expected I, but got Obj
		//IL_016e: Expected Obj, but got I
		//IL_0128: Expected Obj, but got I
		//IL_013f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0144: Expected Obj, but got Unknown
		//IL_00b7: Unknown result type (might be due to invalid IL or missing references)
		//IL_00bc: Expected Obj, but got Unknown
		//IL_01aa: Expected Obj, but got I
		//IL_030e: Expected Obj, but got I
		//IL_0369: Expected Obj, but got I
		//IL_0369: Expected Obj, but got I
		//IL_0372: Expected I, but got Obj
		IEnumerator enumerator = container.GetEnumerator();
		object obj = default;
		object obj2 = default;
		object obj15 = default;
		object obj16 = default;
		Transform transform2 = default;
		while (true)
		{
			object obj4;
			object obj12;
			if (obj != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				if (obj2 != null)
				{
					bool flag = obj == null;
					Transform transform = null;
					if (flag)
					{
						goto IL_0386;
					}
					object obj3 = obj;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v173 @ r10_v9+12E]");
					if ((nint)0 >= (nint)0)
					{
						goto IL_00e0;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v173 @ r10_v9+B0]");
					obj4 = 0;
					object obj5 = 0;
					while (true)
					{
						object obj6 = obj5 + obj5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v633 @ r8_v16+v501 @ rax_v60*8]");
						if (0 == (nint)typeof(IEnumerator))
						{
							break;
						}
						obj5++;
						object obj7 = obj5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v173 @ r10_v9+12E]");
						if ((nint)obj7 < 0)
						{
							continue;
						}
						goto IL_00e0;
					}
					object obj8 = obj5 + obj5;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v633 @ r8_v16+8+v626 @ rcx_v41*8]");
					object obj9 = (nint)0 + (nint)1;
					object obj10 = obj9 << 4;
					object obj11 = obj10 + 312;
					obj12 = obj11 + obj3;
					goto IL_0404;
				}
				object obj13 = (object)(&obj);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
				object obj14 = (object)(&obj);
				obj14 = obj15;
				if (obj15 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				break;
			}
			throw new NullReferenceException();
			IL_00e0:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
			obj4 = 1;
			obj12 = obj16;
			goto IL_0404;
			IL_0386:
			throw new NullReferenceException();
			IL_0404:
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v634 @ rdx_v26] (should have been resolved before IL gen)");
			nint num = (nint)typeof(Transform);
			nint num2 = (nint)transform2;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v652 @ rcx_v32 (Il2CppClass<UnityEngine.Transform>)+130]");
			object obj17 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v232 @ r9_v8 (Il2CppMethodInfo)+130]");
			nint num3 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v652 @ rcx_v32 (Il2CppClass<UnityEngine.Transform>)+130]");
			if (num3 >= 0)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v232 @ r9_v8 (Il2CppMethodInfo)+C8]");
				object obj18 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v687 @ rax_v51+FFFFFFF8+v671 @ rax_v50*8]");
				if (0 == (nint)typeof(Transform))
				{
					GameObject obj19 = transform2.gameObject;
					UnityEngine.Object.Destroy(obj19);
					continue;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_0386;
		}
		List<object>.Enumerator enumerator2 = default;
		object obj20 = default;
		while (true)
		{
			if (enumerator2.MoveNext())
			{
				_003C_003Ec__DisplayClass40_0 CS_0024_003C_003E8__locals7 = new _003C_003Ec__DisplayClass40_0();
				if (CS_0024_003C_003E8__locals7 != null)
				{
					CS_0024_003C_003E8__locals7._003C_003E4__this = this;
					GameObject gameObject = UnityEngine.Object.Instantiate(optionButtonPrefab, container);
					if ((object)gameObject != null)
					{
						InteractionOptionButton component = gameObject.GetComponent<InteractionOptionButton>();
						if (obj20 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v670 @ stack_-70+20]");
							CS_0024_003C_003E8__locals7.capturedAction = (Action)0;
							Action action = () =>
							{
								CharacterInteractionMenu characterInteractionMenu = CS_0024_003C_003E8__locals7._003C_003E4__this;
								characterInteractionMenu.inApproachFlow = false;
								CS_0024_003C_003E8__locals7._003C_003E4__this.CloseAll();
								Action action2 = CS_0024_003C_003E8__locals7.capturedAction;
								if (CS_0024_003C_003E8__locals7.capturedAction != null)
								{
									IntPtr invoke_impl = ((Delegate)action2).invoke_impl;
									IntPtr method = ((Delegate)action2).method;
									IntPtr method_code = ((Delegate)action2).method_code;
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v75 @ rax_v4 (System.IntPtr) (should have been resolved before IL gen)");
								}
							};
							if ((object)component == null)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v670 @ stack_-70+10]");
							nint num4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v670 @ stack_-70+18]");
							component.Setup((string)num4, (Sprite)0, action);
							nint num2 = (nint)action;
							continue;
						}
						throw new NullReferenceException();
					}
					throw new NullReferenceException();
				}
				throw new NullReferenceException();
			}
			((List<MenuOption>.Enumerator*)(&enumerator2))->Dispose();
			return;
		}
		throw new NullReferenceException();
	}

	private List<MenuOption> BuildArinOptions()
	{
		List<MenuOption> list = new List<MenuOption>();
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67C9]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		string label = UIText.Get("ui.interact.chat");
		Action action = OnChat_Arin;
		MenuOption menuOption = null;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		menuOption.label = label;
		menuOption.icon = iconChat;
		menuOption.action = action;
		int version = list._version + 1;
		list._version = version;
		MenuOption[] items = list._items;
		if (list._size >= items.Length)
		{
			((List<object>)(object)list).AddWithResize((object)menuOption);
		}
		else
		{
			int size = list._size + 1;
			list._size = size;
			if (list._size >= items.Length)
			{
				return (List<MenuOption>)(object)new IndexOutOfRangeException();
			}
			int num = default;
			items[num] = menuOption;
		}
		if (ArinLobbyFlow.Instance != null && ArinLobbyFlow.CanCall)
		{
			string label2 = LockerTexts.Get("lobby.menu.massage_ready");
			Action action2 = _003C_003Ec._003C_003E9__41_0;
			if (_003C_003Ec._003C_003E9__41_0 == null)
			{
				action2 = (_003C_003Ec._003C_003E9__41_0 = () =>
				{
					ArinLobbyFlow.Instance.CallArin();
				});
			}
			MenuOption item = new MenuOption(label2, iconChat, action2);
			list.Add(item);
		}
		return list;
	}

	private List<MenuOption> BuildDanaOptions()
	{
		List<MenuOption> list = new List<MenuOption>();
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67C9]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		string label = UIText.Get("ui.interact.chat");
		Action action = OnChat_Dana;
		MenuOption menuOption = null;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		menuOption.label = label;
		menuOption.icon = iconChat;
		menuOption.action = action;
		int version = list._version + 1;
		list._version = version;
		MenuOption[] items = list._items;
		if (list._size >= items.Length)
		{
			((List<object>)(object)list).AddWithResize((object)menuOption);
		}
		else
		{
			int size = list._size + 1;
			list._size = size;
			if (list._size >= items.Length)
			{
				goto IL_039f;
			}
			int num = default;
			items[num] = menuOption;
		}
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (nowPlayer._shopState == 0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67CB]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string label2 = UIText.Get("ui.interact.approach");
			Action action2 = OnApproach_Dana;
			MenuOption menuOption2 = null;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			menuOption2.label = label2;
			menuOption2.icon = iconApproach;
			menuOption2.action = action2;
			list.Add(menuOption2);
		}
		string label3 = UIText.Get("ui.interact.secret_code");
		Sprite icon = ((!(iconSecretCode != null)) ? iconGift : iconSecretCode);
		Action action3 = OnSecretCode_Dana;
		MenuOption menuOption3 = null;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		menuOption3.label = label3;
		menuOption3.icon = icon;
		menuOption3.action = action3;
		int version2 = list._version + 1;
		list._version = version2;
		MenuOption[] items2 = list._items;
		if (list._size >= items2.Length)
		{
			((List<object>)(object)list).AddWithResize((object)menuOption3);
		}
		else
		{
			int size2 = list._size + 1;
			list._size = size2;
			if (list._size >= items2.Length)
			{
				goto IL_039f;
			}
			int num2 = default;
			items2[num2] = menuOption3;
		}
		return list;
		IL_039f:
		return (List<MenuOption>)(object)new IndexOutOfRangeException();
	}

	private static string LabelChat()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67C9]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		return UIText.Get("ui.interact.chat");
	}

	private static string LabelGift()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67CA]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		return UIText.Get("ui.interact.gift");
	}

	private static string LabelApproach()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67CB]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		return UIText.Get("ui.interact.approach");
	}

	private bool CanApproach()
	{
		//IL_005b: Expected I4, but got Obj
		DataManager instance = DataManager.instance;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				return nowPlayer._shopState == 0;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private void OnChat_Arin()
	{
		//IL_0025: Expected I, but got Obj
		//IL_0066: Expected Obj, but got I4
		//IL_0175: Expected Obj, but got I4
		//IL_007d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0082: Expected Obj, but got Unknown
		//IL_0152: Expected Obj, but got I4
		DialogueTrigger._003C_003Ec__DisplayClass34_0 CS_0024_003C_003E8__locals3 = new DialogueTrigger._003C_003Ec__DisplayClass34_0();
		DataManager instance = DataManager.instance;
		CS_0024_003C_003E8__locals3.player = instance.nowPlayer;
		nint num = (nint)typeof(ArinChat);
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v179 @ rcx_v9 (Il2CppClass<WRMY.Lobby.ArinChat>)+E4]");
		bool flag = (nint)0 == 0;
		ArinChat.Pick pick = ArinChat.Next(CS_0024_003C_003E8__locals3.player);
		object obj = pick.kind - 1;
		Action onEnd2;
		if (!flag)
		{
			object obj2 = obj - 1;
			if (!flag)
			{
				Action onEnd;
				if ((nint)obj2 != 1)
				{
					onEnd = null;
				}
				else
				{
					Action action = () =>
					{
						ArinChat.ApplyWentHome(CS_0024_003C_003E8__locals3.player);
						TimeSlotCard.GoToLobby();
					};
					onEnd = action;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
				dialogueTrigger.ArinTalk((string)pick.kind, onEnd);
				return;
			}
			Action action2 = dialogueTrigger.ShowArinPesterChoice;
			onEnd2 = action2;
		}
		else
		{
			onEnd2 = null;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
		dialogueTrigger.ArinMonologue((string)pick.kind, onEnd2);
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
				if (~(nowPlayer2.receptionPlayedToday ? 1u : 0u) == 0)
				{
					this.dialogueTrigger.Approach_Dana_RageBlocked();
					return;
				}
				Action onEnd = ShowReceptionTimeChoice;
				this.dialogueTrigger.Approach_Dana_Intro(onEnd);
				return;
			}
		}
		DialogueTrigger dialogueTrigger = this.dialogueTrigger;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6777]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		DialogueManager dialogueManager = dialogueTrigger.dialogueManager;
		dialogueManager.OnDialogueLineStart = null;
		DialogueManager dialogueManager2 = dialogueTrigger.dialogueManager;
		dialogueManager2.OnDialogueEnd = null;
		dialogueTrigger.dialogueManager.ShowDialogue("Approach/Dana/arin_waiting");
	}

	private void OnSecretCode_Dana()
	{
		inApproachFlow = true;
		Font font;
		if (DataManager.instance != null)
		{
			DataManager instance = DataManager.instance;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6726]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = PlayerPrefs.GetInt("Language", 1);
			if (instance.fonts != null)
			{
				Font[] fonts = instance.fonts;
				if (num < fonts.Length)
				{
					font = fonts[num];
					goto IL_0140;
				}
			}
		}
		font = null;
		goto IL_0140;
		IL_0140:
		Transform layer = transform;
		Func<string, string> check = _003C_003Ec._003C_003E9__53_0;
		if (_003C_003Ec._003C_003E9__53_0 == null)
		{
			check = (_003C_003Ec._003C_003E9__53_0 = (string code) =>
			{
				if (!(code == "I DUNNO"))
				{
					return (string)null;
				}
				DataManager instance2 = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					PlayerData nowPlayer = instance2.nowPlayer;
					int maxObedienceLevel = GameState.MaxObedienceLevel;
					if (instance2.nowPlayer != null)
					{
						if (nowPlayer.receptionObedienceLevel < maxObedienceLevel)
						{
							nowPlayer.receptionObedienceLevel = maxObedienceLevel;
							nowPlayer.receptionObedienceExp = 0;
						}
						DataManager.instance.AutoSave();
						string format = UIText.Get("ui.secret.success");
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg = default;
						return string.Format(format, arg);
					}
				}
				return (string)(object)new NullReferenceException();
			});
		}
		Action onClosed = () =>
		{
			inApproachFlow = false;
		};
		SecretCodeWindow secretCodeWindow = SecretCodeWindow.Show(layer, font, check, onClosed);
	}

	private void ShowReceptionTimeChoice()
	{
		//IL_02c3: Expected Obj, but got I
		//IL_02d3: Expected Obj, but got I
		//IL_00d0: Expected Obj, but got I4
		//IL_032d: Expected Obj, but got I
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		List<string> list = new List<string>();
		List<bool> list2 = new List<bool>();
		int num = 0;
		object arg = default;
		object arg2 = default;
		while (true)
		{
			string[] receptionTimeKeys = ReceptionTimeKeys;
			if (num >= receptionTimeKeys.Length)
			{
				break;
			}
			string[] receptionTimeKeys2 = ReceptionTimeKeys;
			string format = UIText.Get(receptionTimeKeys2[num]);
			float num2 = ReceptionInitializer.MinutesFor(num);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string text = string.Format(format, arg);
			int num3 = ReceptionInitializer.UnlockPlays(num);
			object obj = num3 - nowPlayer.receptionPlayCount;
			bool flag = (nint)obj <= 0;
			string item = text;
			if (!flag)
			{
				string format2 = UIText.Get("ui.reception.time.locked");
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				string text2 = string.Format(format2, text, arg2);
				object obj2 = obj;
				item = text2;
			}
			list.Add(item);
			object obj3 = obj ^ obj;
			object obj4 = obj & obj3;
			bool flag2 = (nint)obj4 < 0;
			bool flag3 = (nint)obj < 0;
			bool flag4 = obj == null;
			bool flag5 = flag3 != flag2;
			bool item2 = flag5 | flag4;
			list2.Add(item2);
			num++;
			float num4 = num2;
		}
		string text3 = UIText.Get("ui.reception.time.cancel");
		int version = list._version + 1;
		list._version = version;
		string[] items = list._items;
		int size = list._size;
		if (list._size >= items.Length)
		{
			((List<object>)(object)list).AddWithResize((object)text3);
		}
		else
		{
			int size2 = list._size + 1;
			list._size = size2;
			items[size] = text3;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v301 @ rax_v16 (System.Collections.Generic.List`1<System.Boolean>)+1C]");
		_ = (nint)0 + (nint)1;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v301 @ rax_v16 (System.Collections.Generic.List`1<System.Boolean>)+10]");
		object obj5 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v301 @ rax_v16 (System.Collections.Generic.List`1<System.Boolean>)+18]");
		object obj6 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v301 @ rax_v16 (System.Collections.Generic.List`1<System.Boolean>)+18]");
		nint num5 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ rdx_v12+18]");
		if (num5 >= 0)
		{
			list2.AddWithResize(true);
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v301 @ rax_v16 (System.Collections.Generic.List`1<System.Boolean>)+18]");
			object obj7 = (nint)0 + (nint)1;
			_ = 1;
		}
		inApproachFlow = true;
		Font font;
		if (DataManager.instance != null)
		{
			DataManager instance2 = DataManager.instance;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6726]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num6 = PlayerPrefs.GetInt("Language", 1);
			if (instance2.fonts != null)
			{
				Font[] fonts = instance2.fonts;
				if (num6 < fonts.Length)
				{
					font = fonts[num6];
					goto IL_04a4;
				}
			}
		}
		font = null;
		goto IL_04a4;
		IL_04a4:
		Transform layer = transform;
		Action<int> action = (int picked) =>
		{
			inApproachFlow = false;
			string[] receptionTimeKeys3 = ReceptionTimeKeys;
			if (picked < receptionTimeKeys3.Length)
			{
				DataManager instance3 = DataManager.instance;
				PlayerData nowPlayer2 = instance3.nowPlayer;
				nowPlayer2.receptionTimeOption = picked;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67D3]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				playerManager.ShowPlayer("L1");
				MonoBehaviour monoBehaviour = fadeInOut;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v86 @ rbx_v5 (UnityEngine.MonoBehaviour)+3A]");
				if ((nint)0 == 0)
				{
					_ = 1;
					monoBehaviour.StopAllCoroutines();
					IEnumerator routine = ((FadeInOut)monoBehaviour).FadeOutAndLoad("Scenes/Reception");
					Coroutine coroutine = monoBehaviour.StartCoroutine(routine);
				}
			}
		};
		string text4 = UIText.Get("ui.reception.time.title");
		Action<int> onPick = default;
		string title = default;
		IList<bool> list3 = default;
		ChoiceOverlay choiceOverlay = ChoiceOverlay.Show(layer, choiceRowSprite, font, list, onPick, title, list3);
	}

	private void StartReception(int timeOption)
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		nowPlayer.receptionTimeOption = timeOption;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67D3]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		playerManager.ShowPlayer("L1");
		MonoBehaviour monoBehaviour = fadeInOut;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v82 @ rbx_v3 (UnityEngine.MonoBehaviour)+3A]");
		if ((nint)0 == 0)
		{
			_ = 1;
			monoBehaviour.StopAllCoroutines();
			IEnumerator routine = ((FadeInOut)monoBehaviour).FadeOutAndLoad("Scenes/Reception");
			Coroutine coroutine = monoBehaviour.StartCoroutine(routine);
		}
	}

	private void GoToReception()
	{
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A67D3]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		playerManager.ShowPlayer("L1");
		MonoBehaviour monoBehaviour = fadeInOut;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rbx_v3 (UnityEngine.MonoBehaviour)+3A]");
		if ((nint)0 == 0)
		{
			_ = 1;
			monoBehaviour.StopAllCoroutines();
			IEnumerator routine = ((FadeInOut)monoBehaviour).FadeOutAndLoad("Scenes/Reception");
			Coroutine coroutine = monoBehaviour.StartCoroutine(routine);
		}
	}

	public CharacterInteractionMenu()
	{
		//IL_000f: Expected VT, but got I8
		//IL_002f: Expected I4, but got I8
		_ = 1121189888;
		sortingOrder = 10;
		openedFrame = -1;
		menuEnabled = true;
	}
}

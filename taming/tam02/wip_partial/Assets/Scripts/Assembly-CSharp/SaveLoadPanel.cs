using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class SaveLoadPanel : MonoBehaviour
{
	public enum Mode
	{
		Load = 0,
		Save = 1
	}

	[Header("Window")]
	[Tooltip("Shown while the window is open")]
	[SerializeField]
	private GameObject contents;

	[SerializeField]
	private Image background;

	[SerializeField]
	private Sprite saveBackground;

	[SerializeField]
	private Sprite loadBackground;

	[SerializeField]
	private Button closeButton;

	[Tooltip("Ask before loading. Off on the title screen (nothing to lose there)")]
	[SerializeField]
	private bool confirmLoad = true;

	[Header("Confirm Button")]
	[SerializeField]
	private Button confirmButton;

	[Tooltip("Confirm button sprite per language: 0 JP, 1 EN, 2 KR, 3 TW, 4 CN")]
	[SerializeField]
	private Sprite[] confirmSprites = new Sprite[5];

	[Header("Slots")]
	[SerializeField]
	private SaveSlot slotPrefab;

	[Tooltip("Parent the slots are spawned under (the scroll view Content with a Vertical Layout Group)")]
	[SerializeField]
	private Transform slotParent;

	[Tooltip("Number of slots including the auto save slot 0")]
	[SerializeField]
	private int slotCount = 11;

	[Header("Confirm Dialog")]
	[SerializeField]
	private GameObject dialog;

	[SerializeField]
	private Text dialogText;

	[SerializeField]
	private Button dialogYes;

	[SerializeField]
	private Button dialogNo;

	[CompilerGenerated]
	private Action m_Saved;

	private Mode mode;

	private SaveSlot[] slots;

	private int selected = -1;

	private Action pendingAction;

	public bool IsOpen
	{
		get
		{
			//IL_0041: Expected I4, but got Obj
			if ((object)contents != null)
			{
				return contents.activeSelf;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public event Action Saved
	{
		[CompilerGenerated]
		add
		{
			//IL_0084: Unknown result type (might be due to invalid IL or missing references)
			//IL_0089: Expected Obj, but got Unknown
			object obj = this + 152;
			Delegate obj2 = this.m_Saved;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj3 = Delegate.Combine(obj2, value);
				bool flag = (object)obj3 == null;
				Delegate obj4 = null;
				if (!flag)
				{
					bool flag2 = (object)obj3.GetType() != typeof(Action);
					obj4 = null;
					if (!flag2)
					{
						obj4 = obj3;
					}
					if ((object)obj4 == null)
					{
						break;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj2;
				obj2 = obj5;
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
			//IL_0084: Unknown result type (might be due to invalid IL or missing references)
			//IL_0089: Expected Obj, but got Unknown
			object obj = this + 152;
			Delegate obj2 = this.m_Saved;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj3 = Delegate.Remove(obj2, value);
				bool flag = (object)obj3 == null;
				Delegate obj4 = null;
				if (!flag)
				{
					bool flag2 = (object)obj3.GetType() != typeof(Action);
					obj4 = null;
					if (!flag2)
					{
						obj4 = obj3;
					}
					if ((object)obj4 == null)
					{
						break;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj2;
				obj2 = obj5;
				if (!flag3)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
	}

	private void Awake()
	{
		//IL_0484: Unknown result type (might be due to invalid IL or missing references)
		//IL_0489: Expected Obj, but got Unknown
		//IL_0073: Expected I, but got Obj
		//IL_0083: Expected Obj, but got I
		//IL_0098: Expected Obj, but got I
		//IL_0115: Expected Obj, but got I
		//IL_0159: Expected Obj, but got I
		SaveSlot[] array = new SaveSlot[slotCount];
		SaveSlot saveSlot = (SaveSlot)(this + 168);
		slots = array;
		bool flag = slotCount <= 0;
		SaveLoadPanel saveLoadPanel = (SaveLoadPanel)(object)array;
		int num = 0;
		if (flag)
		{
			goto IL_0192;
		}
		Transform transform;
		while (true)
		{
			SaveSlot[] array2 = slots;
			SaveSlot saveSlot2 = UnityEngine.Object.Instantiate(slotPrefab, slotParent);
			bool flag2 = slots == null;
			transform = slotParent;
			saveSlot = slotPrefab;
			if (flag2)
			{
				break;
			}
			if ((object)saveSlot2 != null)
			{
				nint num2 = (nint)array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rdx_v8 (Il2CppClass<SaveSlot[]>)+40]");
				transform = (Transform)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v403 @ rdx_v8 (Il2CppClass<SaveSlot[]>)+40]");
				SaveSlot saveSlot3 = UnityEngine.Object.Instantiate(saveSlot2, (Transform)0);
				bool flag3 = (object)saveSlot3 == null;
				saveSlot = saveSlot2;
				if (flag3)
				{
					SaveSlot saveSlot4 = UnityEngine.Object.Instantiate(saveSlot, transform);
					throw saveSlot4;
				}
			}
			array2[num] = saveSlot2;
			saveSlot = (SaveSlot)(object)slots;
			bool flag4 = slots == null;
			transform = (Transform)(object)saveSlot2;
			if (flag4)
			{
				break;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rcx_v13 (SaveSlot)+20+v119 @ rdi_v2 (System.Int32)*8]");
			saveSlot = (SaveSlot)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rcx_v13 (SaveSlot)+20+v119 @ rdi_v2 (System.Int32)*8]");
			bool flag5 = (nint)0 == 0;
			transform = (Transform)(object)saveSlot2;
			if (flag5)
			{
				break;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rcx_v13 (SaveSlot)+20+v119 @ rdi_v2 (System.Int32)*8]");
			((SaveSlot)0).Init(this, num);
			int num3 = num + 1;
			bool flag6 = num3 < slotCount;
			saveLoadPanel = this;
			num = num3;
			if (flag6)
			{
				continue;
			}
			goto IL_0192;
		}
		goto IL_0463;
		IL_0463:
		throw new NullReferenceException();
		IL_0192:
		Button button = closeButton;
		bool flag7 = (object)closeButton == null;
		transform = (Transform)(object)saveLoadPanel;
		if (!flag7)
		{
			UnityAction unityAction = Close;
			bool flag8 = button.onClick == null;
			transform = (Transform)(object)this;
			saveSlot = (SaveSlot)(object)unityAction;
			if (!flag8)
			{
				button.onClick.AddListener(unityAction);
				Button button2 = confirmButton;
				bool flag9 = (object)confirmButton == null;
				transform = (Transform)(object)unityAction;
				saveSlot = (SaveSlot)(object)button.onClick;
				if (!flag9)
				{
					UnityAction unityAction2 = OnConfirmClicked;
					bool flag10 = button2.onClick == null;
					transform = (Transform)(object)this;
					saveSlot = (SaveSlot)(object)unityAction2;
					if (!flag10)
					{
						button2.onClick.AddListener(unityAction2);
						Button button3 = dialogYes;
						bool flag11 = (object)dialogYes == null;
						transform = (Transform)(object)unityAction2;
						saveSlot = (SaveSlot)(object)button2.onClick;
						if (!flag11)
						{
							UnityAction unityAction3 = OnDialogYes;
							bool flag12 = button3.onClick == null;
							transform = (Transform)(object)this;
							saveSlot = (SaveSlot)(object)unityAction3;
							if (!flag12)
							{
								button3.onClick.AddListener(unityAction3);
								Button button4 = dialogNo;
								bool flag13 = (object)dialogNo == null;
								transform = (Transform)(object)unityAction3;
								saveSlot = (SaveSlot)(object)button3.onClick;
								if (!flag13)
								{
									UnityAction unityAction4 = () =>
									{
										dialog.SetActive(value: false);
									};
									bool flag14 = button4.onClick == null;
									transform = (Transform)(object)this;
									saveSlot = (SaveSlot)(object)unityAction4;
									if (!flag14)
									{
										button4.onClick.AddListener(unityAction4);
										bool flag15 = (object)contents == null;
										transform = (Transform)(object)unityAction4;
										saveSlot = (SaveSlot)(object)contents;
										if (!flag15)
										{
											contents.SetActive(value: false);
											bool flag16 = (object)dialog == null;
											transform = null;
											saveSlot = (SaveSlot)(object)dialog;
											if (!flag16)
											{
												dialog.SetActive(value: false);
												return;
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_0463;
	}

	public void Open(Mode newMode)
	{
		mode = newMode;
		Sprite sprite = ((newMode != Mode.Save) ? loadBackground : saveBackground);
		background.sprite = sprite;
		int num = PlayerPrefs.GetInt("Language", 1);
		if (num >= 0)
		{
			Sprite[] array = confirmSprites;
			if (num < array.Length && array[num] != null)
			{
				Image image = confirmButton.image;
				Sprite[] array2 = confirmSprites;
				image.sprite = array2[num];
			}
		}
		dialog.SetActive(value: false);
		contents.SetActive(value: true);
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 216 Invalid \"Jump target not found in method: 0x1805E0000\"");
		throw new NullReferenceException();
	}

	public void Close()
	{
		dialog.SetActive(value: false);
		contents.SetActive(value: false);
	}

	public void Refresh()
	{
		Font currentFont = DataManager.instance.GetCurrentFont();
		SaveSlot[] array = slots;
		int num = 0;
		int num2 = 0;
		bool flag3;
		do
		{
			if (num2 < array.Length)
			{
				SaveSlot[] array2 = slots;
				PlayerData data = DataManager.instance.PeekSlot(num);
				array2[num].Show(data, currentFont);
				SaveSlot[] array3 = slots;
				SaveSlot saveSlot;
				bool flag;
				if (mode == Mode.Save)
				{
					saveSlot = array3[num];
					flag = true;
				}
				else
				{
					SaveSlot saveSlot2 = array3[num];
					flag = saveSlot2.HasData;
					saveSlot = array3[num];
				}
				bool flag2 = !flag;
				bool available = !flag2;
				saveSlot.SetAvailable(available);
				array = slots;
				num++;
				flag3 = slots != null;
				num2 = num;
				continue;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 258 Invalid \"Jump target not found in method: 0x1805E0260\"");
			break;
		}
		while (flag3);
		throw new NullReferenceException();
	}

	public void OnSlotClicked(int index)
	{
		SaveSlot[] array = slots;
		SaveSlot saveSlot = array[index];
		if (saveSlot.Available)
		{
			Select(index);
		}
		else
		{
			array[index].Shake();
		}
	}

	public void OnSlotDoubleClicked(int index)
	{
		if (index == selected)
		{
			OnConfirmClicked();
		}
	}

	public void Select(int index)
	{
		//IL_001d: Expected Obj, but got I4
		//IL_0026: Expected Obj, but got I4
		//IL_0058: Unknown result type (might be due to invalid IL or missing references)
		//IL_005d: Expected Obj, but got Unknown
		//IL_0095: Unknown result type (might be due to invalid IL or missing references)
		//IL_009a: Expected Obj, but got Unknown
		selected = index;
		SaveSlot[] array = slots;
		object obj = 0;
		object obj2 = 0;
		while ((nint)obj < array.Length)
		{
			SaveSlot[] array2 = slots;
			SaveSlot saveSlot = array2[obj2];
			object obj3 = obj2 - index;
			bool flag = obj3 == null;
			saveSlot.selected = flag;
			saveSlot.UpdateLook();
			array = slots;
			obj2++;
			obj = obj2;
		}
		int num = index >> 31;
		int interactable = num ^ 1;
		confirmButton.interactable = (byte)interactable != 0;
	}

	private void OnConfirmClicked()
	{
		if (selected < 0)
		{
			return;
		}
		SaveSlot[] array = slots;
		int num = selected;
		SaveSlot saveSlot = array[num];
		if (saveSlot.IsShaking)
		{
			return;
		}
		string text2;
		Action onYes;
		if (mode != Mode.Save)
		{
			if (!confirmLoad)
			{
				if (selected >= 0)
				{
					SaveSlot[] array2 = slots;
					int num2 = selected;
					SaveSlot saveSlot2 = array2[num2];
					if (saveSlot2.HasData)
					{
						DataManager instance = DataManager.instance;
						instance.nowSlot = selected;
						DataManager.instance.LoadData();
						FadeInOut.Instance.FadeOutAndLoadScene("Scenes/Lobby");
					}
					else
					{
						int num3 = selected;
						array2[num3].Shake();
					}
				}
				return;
			}
			string text = ConfirmWindowManager.ConfirmText("ui.confirm.load");
			nint method = default;
			Action action = new Action(this, method);
			text2 = text;
			onYes = action;
			method = 0;
		}
		else
		{
			int num4 = selected;
			SaveSlot saveSlot3 = array[num4];
			string text3 = ((!saveSlot3.HasData) ? UIText.Get("ui.confirm.save") : ConfirmWindowManager.ConfirmText("ui.confirm.save"));
			Action action = null;
			text2 = text3;
			onYes = action;
			nint method = 0;
		}
		ShowDialog(text2, onYes);
	}

	private void ShowDialog(string text, Action onYes)
	{
		pendingAction = onYes;
		dialogText.text = text;
		dialog.SetActive(value: true);
	}

	private void OnDialogYes()
	{
		dialog.SetActive(value: false);
		Action action = pendingAction;
		if (pendingAction != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v25.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
		}
		pendingAction = null;
	}

	private void SaveSelected()
	{
		if (selected >= 0)
		{
			DataManager instance = DataManager.instance;
			instance.nowSlot = selected;
			DataManager.instance.SaveData();
			Refresh();
			Action action = this.m_Saved;
			if (this.m_Saved != null)
			{
				IntPtr invoke_impl = ((Delegate)action).invoke_impl;
				IntPtr method = ((Delegate)action).method;
				IntPtr method_code = ((Delegate)action).method_code;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v99 @ rax_v12 (System.IntPtr) (should have been resolved before IL gen)");
			}
		}
	}

	private void LoadSelected()
	{
		if (selected >= 0)
		{
			SaveSlot[] array = slots;
			int num = selected;
			SaveSlot saveSlot = array[num];
			if (saveSlot.HasData)
			{
				DataManager instance = DataManager.instance;
				instance.nowSlot = selected;
				DataManager.instance.LoadData();
				FadeInOut.Instance.FadeOutAndLoadScene("Scenes/Lobby");
			}
			else
			{
				int num2 = selected;
				array[num2].Shake();
			}
		}
	}

	public SaveLoadPanel()
	{
		//IL_0043: Expected I4, but got I8
	}
}

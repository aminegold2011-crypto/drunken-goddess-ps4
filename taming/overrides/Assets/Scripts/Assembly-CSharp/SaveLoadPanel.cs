using System;
using UnityEngine;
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
	public GameObject contents;

	[SerializeField]
	public Image background;

	[SerializeField]
	private Sprite saveBackground;

	[SerializeField]
	public Sprite loadBackground;

	[SerializeField]
	private Button closeButton;

	[Tooltip("Ask before loading. Off on the title screen (nothing to lose there)")]
	[SerializeField]
	private bool confirmLoad = true;

	[Header("Confirm Button")]
	[SerializeField]
	public Button confirmButton;

	[Tooltip("Confirm button sprite per language: 0 JP, 1 EN, 2 KR, 3 TW, 4 CN")]
	[SerializeField]
	public Sprite[] confirmSprites = new Sprite[5];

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
	public GameObject dialog;

	[SerializeField]
	private Text dialogText;

	[SerializeField]
	private Button dialogYes;

	[SerializeField]
	private Button dialogNo;

	public Mode mode;

	public SaveSlot[] slots;

	public int selected = -1;

	private Action pendingAction;

	public event Action Saved;

	public bool IsOpen
	{
		get
		{
			if (contents != null)
			{
				return contents.activeSelf;
			}
			return false;
		}
	}

	private void Awake()
	{
		slots = new SaveSlot[slotCount];
		for (int i = 0; i < slotCount; i++)
		{
			SaveSlot saveSlot = UnityEngine.Object.Instantiate(slotPrefab, slotParent);
			slots[i] = saveSlot;
			slots[i].Init(this, i);
		}
		closeButton.onClick.AddListener(Close);
		confirmButton.onClick.AddListener(OnConfirmClicked);
		dialogYes.onClick.AddListener(OnDialogYes);
		dialogNo.onClick.AddListener(delegate
		{
			dialog.SetActive(false);
		});
		contents.SetActive(false);
		dialog.SetActive(false);
	}

	public void Open(Mode newMode)
	{
		mode = newMode;
		background.sprite = ((newMode == Mode.Save) ? saveBackground : loadBackground);
		int num = PlayerPrefs.GetInt("Language", 1);
		if (num >= 0 && num < confirmSprites.Length && confirmSprites[num] != null)
		{
			confirmButton.image.sprite = confirmSprites[num];
		}
		dialog.SetActive(false);
		contents.SetActive(true);
		Refresh();
	}

	public void Close()
	{
		dialog.SetActive(false);
		contents.SetActive(false);
	}

	public void Refresh()
	{
		Font currentFont = DataManager.instance.GetCurrentFont();
		for (int i = 0; i < slots.Length; i++)
		{
			PlayerData data = DataManager.instance.PeekSlot(i);
			slots[i].Show(data, currentFont);
			bool available = ((mode == Mode.Save) ? true : slots[i].HasData);
			slots[i].SetAvailable(available);
		}
	}

	public void OnSlotClicked(int index)
	{
		SaveSlot saveSlot = slots[index];
		if (saveSlot.Available)
		{
			Select(index);
		}
		else
		{
			slots[index].Shake();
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
		selected = index;
		for (int i = 0; i < slots.Length; i++)
		{
			SaveSlot saveSlot = slots[i];
			saveSlot.selected = (i == index);
			saveSlot.UpdateLook();
		}
		confirmButton.interactable = (index >= 0);
	}

	public void OnConfirmClicked()
	{
		if (selected < 0)
		{
			return;
		}
		SaveSlot saveSlot = slots[selected];
		if (saveSlot.IsShaking)
		{
			return;
		}
		string text;
		Action onYes;
		if (mode != Mode.Save)
		{
			if (!confirmLoad)
			{
				LoadSelected();
				return;
			}
			text = ConfirmWindowManager.ConfirmText("ui.confirm.load");
			onYes = LoadSelected;
		}
		else
		{
			SaveSlot saveSlot2 = slots[selected];
			text = (saveSlot2.HasData ? ConfirmWindowManager.ConfirmText("ui.confirm.save") : UIText.Get("ui.confirm.save"));
			onYes = SaveSelected;
		}
		ShowDialog(text, onYes);
	}

	private void ShowDialog(string text, Action onYes)
	{
		pendingAction = onYes;
		dialogText.text = text;
		dialog.SetActive(true);
	}

	private void OnDialogYes()
	{
		dialog.SetActive(false);
		Action action = pendingAction;
		if (action != null)
		{
			action();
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
			Action action = Saved;
			if (action != null)
			{
				action();
			}
		}
	}

	private void LoadSelected()
	{
		if (selected >= 0)
		{
			SaveSlot saveSlot = slots[selected];
			if (saveSlot.HasData)
			{
				DataManager instance = DataManager.instance;
				instance.nowSlot = selected;
				DataManager.instance.LoadData();
				FadeInOut.Instance.FadeOutAndLoadScene("Scenes/Lobby");
			}
			else
			{
				slots[selected].Shake();
			}
		}
	}
}

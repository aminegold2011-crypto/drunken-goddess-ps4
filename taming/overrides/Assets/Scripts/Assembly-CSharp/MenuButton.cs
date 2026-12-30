using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class MenuButton : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	public enum ButtonType
	{
		NewGame = 0,
		Continue = 1,
		Settings = 2,
		Patreon = 3,
		Exit = 4
	}

	[SerializeField]
	private Image normalImage;

	[SerializeField]
	private Image highlightImage;

	[SerializeField]
	private FadeInOut fadeInOut;

	[SerializeField]
	private ButtonType buttonType;

	[SerializeField]
	private GameObject settingMenu;

	[SerializeField]
	private GameObject Lang;

	[SerializeField]
	private SaveLoadPanel saveLoadWindow;

	private void Start()
	{
		if (normalImage != null)
		{
			GameObject gameObject = normalImage.gameObject;
			gameObject.SetActive(value: true);
		}
		if (highlightImage != null)
		{
			GameObject gameObject2 = highlightImage.gameObject;
			gameObject2.SetActive(value: false);
		}
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		if (normalImage != null)
		{
			GameObject gameObject = normalImage.gameObject;
			gameObject.SetActive(value: false);
		}
		if (highlightImage != null)
		{
			GameObject gameObject2 = highlightImage.gameObject;
			gameObject2.SetActive(value: true);
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (normalImage != null)
		{
			GameObject gameObject = normalImage.gameObject;
			gameObject.SetActive(value: true);
		}
		if (highlightImage != null)
		{
			GameObject gameObject2 = highlightImage.gameObject;
			gameObject2.SetActive(value: false);
		}
	}

	public void OnButtonClick()
	{
		// Reconstructed from MenuButton.OnButtonClick IL: the decompiler erased the
		// per-case comparisons into chained `object obj = buttonType - N` temporaries.
		// Case mapping verified against the ButtonType enum and branch bodies.
		if (this.fadeInOut != null)
		{
			FadeInOut fadeInOut = this.fadeInOut;
			if (fadeInOut.isLoading)
			{
				return;
			}
		}
		switch (buttonType)
		{
		case ButtonType.NewGame:
			DataManager.instance.StartNewGame();
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			nowPlayer.opening = false;
			this.fadeInOut.FadeOutAndLoadScene("Scenes/Opening");
			break;
		case ButtonType.Continue:
		{
			SaveLoadPanel saveLoadPanel = saveLoadWindow;
			saveLoadPanel.mode = SaveLoadPanel.Mode.Load;
			saveLoadPanel.background.sprite = saveLoadPanel.loadBackground;
			int num = PlayerPrefs.GetInt("Language", 1);
			if (num >= 0)
			{
				Sprite[] confirmSprites = saveLoadPanel.confirmSprites;
				if (num < confirmSprites.Length && confirmSprites[num] != null)
				{
					Image image = saveLoadPanel.confirmButton.image;
					Sprite[] confirmSprites2 = saveLoadPanel.confirmSprites;
					image.sprite = confirmSprites2[num];
				}
			}
			saveLoadPanel.dialog.SetActive(value: false);
			saveLoadPanel.contents.SetActive(value: true);
			saveLoadPanel.Refresh();
			break;
		}
		case ButtonType.Settings:
			settingMenu.SetActive(value: true);
			Lang.SetActive(value: true);
			break;
		case ButtonType.Patreon:
			Application.OpenURL("https://www.patreon.com/c/WMGames/home");
			break;
		case ButtonType.Exit:
			Application.Quit();
			break;
		}
	}
}

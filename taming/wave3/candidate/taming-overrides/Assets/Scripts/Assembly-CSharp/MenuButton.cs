using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class MenuButton : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	public enum ButtonType
	{
		NewGame,
		Continue,
		Settings,
		Patreon,
		Exit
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
			normalImage.gameObject.SetActive(value: true);
		}
		if (highlightImage != null)
		{
			highlightImage.gameObject.SetActive(value: false);
		}
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		if (normalImage != null)
		{
			normalImage.gameObject.SetActive(value: false);
		}
		if (highlightImage != null)
		{
			highlightImage.gameObject.SetActive(value: true);
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (normalImage != null)
		{
			normalImage.gameObject.SetActive(value: true);
		}
		if (highlightImage != null)
		{
			highlightImage.gameObject.SetActive(value: false);
		}
	}

	public void OnButtonClick()
	{
		if (fadeInOut != null && fadeInOut.IsLoading)
		{
			return;
		}
		switch (buttonType)
		{
		case ButtonType.NewGame:
			DataManager.instance.StartNewGame();
			DataManager.instance.nowPlayer.opening = false;
			fadeInOut.FadeOutAndLoadScene("Scenes/Opening");
			break;
		case ButtonType.Continue:
			saveLoadWindow.Open(SaveLoadPanel.Mode.Load);
			break;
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

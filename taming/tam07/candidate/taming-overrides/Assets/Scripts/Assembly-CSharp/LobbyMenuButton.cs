using UnityEngine;

public class LobbyMenuButton : MonoBehaviour
{
	public enum ButtonType
	{
		Save = 0,
		Load = 1,
		Config = 2,
		Title = 3
	}

	[SerializeField]
	private FadeInOut fadeInOut;

	[SerializeField]
	private ButtonType buttonType;

	[SerializeField]
	private GameObject settingMenu;

	[SerializeField]
	private SaveLoadPanel saveLoadWindow;

	private void Start()
	{
	}

	public void SetActiveTrue()
	{
		base.transform.gameObject.SetActive(value: true);
	}

	public void SetActiveFalse()
	{
		base.transform.gameObject.SetActive(value: false);
	}

	public void OnButtonClick()
	{
		switch (buttonType)
		{
		case ButtonType.Save:
			saveLoadWindow.Open(SaveLoadPanel.Mode.Save);
			break;
		case ButtonType.Load:
			saveLoadWindow.Open(SaveLoadPanel.Mode.Load);
			break;
		case ButtonType.Config:
			settingMenu.SetActive(value: true);
			break;
		case ButtonType.Title:
			fadeInOut.FadeOutAndLoadScene("Scenes/StartMenu");
			break;
		}
	}
}

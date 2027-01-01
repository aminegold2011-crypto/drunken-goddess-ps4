using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;

public class ProfileManager : MonoBehaviour
{
	[Header("Arin Sprite")]
	public Image arin;

	public Sprite arin1;

	public Sprite arin2;

	public Sprite arin3;

	public Sprite arin4;

	[Header("Related Objects")]
	public GameObject textKR;

	public GameObject textEN;

	public GameObject textJP;

	public GameObject textCN;

	public GameObject textTW;

	[Header("Character Parts")]
	[SerializeField]
	private Image clothesImage;

	[Header("Sprite Array")]
	[SerializeField]
	private Sprite[] clothesSprites;

	public void UpdateProfile()
	{
		int num = PlayerPrefs.GetInt("Language", 1);
		textJP.SetActive(num == 0);
		textEN.SetActive(num == 1);
		textKR.SetActive(num == 2);
		textTW.SetActive(num == 3);
		textCN.SetActive(num == 4);
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		int num2;
		if (nowPlayer.currentMonth != 12 && nowPlayer.currentMonth != 1 && nowPlayer.currentMonth != 2)
		{
			if (nowPlayer.currentMonth - 3 <= 2)
			{
				num2 = 1;
			}
			else if (nowPlayer.currentMonth - 6 <= 2)
			{
				num2 = 2;
			}
			else if (nowPlayer.currentMonth - 9 <= 2)
			{
				num2 = 3;
			}
			else
			{
				num2 = 1;
			}
		}
		else
		{
			num2 = 4;
		}
		Sprite[] array = clothesSprites;
		if (num2 <= array.Length && clothesImage != null)
		{
			Sprite[] array2 = clothesSprites;
			clothesImage.sprite = array2[num2 - 1];
		}
		Transform profile = transform;
		ProfileArinLook.Apply(profile);
	}

	public void SetClothes()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		int num;
		if (nowPlayer.currentMonth != 12 && nowPlayer.currentMonth != 1 && nowPlayer.currentMonth != 2)
		{
			if (nowPlayer.currentMonth - 3 <= 2)
			{
				num = 1;
			}
			else if (nowPlayer.currentMonth - 6 <= 2)
			{
				num = 2;
			}
			else if (nowPlayer.currentMonth - 9 <= 2)
			{
				num = 3;
			}
			else
			{
				num = 1;
			}
		}
		else
		{
			num = 4;
		}
		Sprite[] array = clothesSprites;
		if (num <= array.Length && clothesImage != null)
		{
			Sprite[] array2 = clothesSprites;
			clothesImage.sprite = array2[num - 1];
		}
	}
}

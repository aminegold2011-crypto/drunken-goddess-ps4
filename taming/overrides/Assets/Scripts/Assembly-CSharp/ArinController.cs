using UnityEngine;
using UnityEngine.UI;

public class ArinController : MonoBehaviour
{
	[Header("Character Parts")]
	[SerializeField]
	private Image bodyImage;

	[SerializeField]
	private Image blushingImage;

	[SerializeField]
	private Image contemptImage;

	[SerializeField]
	private Image eyebrowImage;

	[SerializeField]
	private Image eyeImage;

	[SerializeField]
	private Image mouthImage;

	[SerializeField]
	private Image clothesImage;

	[Header("Sprite Array")]
	[SerializeField]
	private Sprite[] eyebrowSprites;

	[SerializeField]
	private Sprite[] eyeSprites;

	[SerializeField]
	private Sprite[] mouthSprites;

	[SerializeField]
	private Sprite[] clothesSprites;

	private void Start()
	{
		ResetSpecialEffects();
		SetClothes();
	}

	private void ResetSpecialEffects()
	{
		if (blushingImage != null)
		{
			blushingImage.gameObject.SetActive(false);
		}
		if (contemptImage != null)
		{
			contemptImage.gameObject.SetActive(false);
		}
	}

	public Sprite GetEyebrowSprite(int number)
	{
		return Pick(eyebrowSprites, number);
	}

	public Sprite GetEyeSprite(int number)
	{
		return Pick(eyeSprites, number);
	}

	public Sprite GetMouthSprite(int number)
	{
		return Pick(mouthSprites, number);
	}

	private static Sprite Pick(Sprite[] sprites, int number)
	{
		if (sprites != null && number > 0 && number <= sprites.Length)
		{
			return sprites[number - 1];
		}
		return null;
	}

	public void SetExpression(int eyebrowIndex, int eyeIndex, int mouthIndex)
	{
		SetExpression(eyebrowIndex, eyeIndex, mouthIndex, false, false);
	}

	public void SetExpression(int eyebrowIndex, int eyeIndex, int mouthIndex, bool isBlushing, bool isContempt)
	{
		ResetSpecialEffects();
		if (eyebrowIndex > 0 && eyebrowIndex <= eyebrowSprites.Length && eyebrowImage != null)
		{
			eyebrowImage.sprite = eyebrowSprites[eyebrowIndex - 1];
		}
		if (eyeIndex > 0 && eyeIndex <= eyeSprites.Length && eyeImage != null)
		{
			eyeImage.sprite = eyeSprites[eyeIndex - 1];
		}
		if (mouthIndex > 0 && mouthIndex <= mouthSprites.Length && mouthImage != null)
		{
			mouthImage.sprite = mouthSprites[mouthIndex - 1];
		}
		if (blushingImage != null)
		{
			blushingImage.gameObject.SetActive(isBlushing);
		}
		if (contemptImage != null)
		{
			contemptImage.gameObject.SetActive(isContempt);
		}
	}

	public void SetHappy()
	{
		SetExpression(1, 2, 5, false, false);
	}

	public void SetSad()
	{
		SetExpression(3, 4, 2, false, false);
	}

	public void SetAngry()
	{
		SetExpression(4, 1, 8, false, true);
	}

	public void SetShy()
	{
		SetExpression(2, 6, 3, true, false);
	}

	public void SetClothes()
	{
		int month = DataManager.instance.nowPlayer.currentMonth;
		int index;
		if (month == 12 || month == 1 || month == 2)
		{
			index = 4;
		}
		else if (month <= 5)
		{
			index = 1;
		}
		else if (month <= 8)
		{
			index = 2;
		}
		else if (month <= 11)
		{
			index = 3;
		}
		else
		{
			index = 1;
		}
		if (index <= clothesSprites.Length && clothesImage != null)
		{
			clothesImage.sprite = clothesSprites[index - 1];
		}
	}
}

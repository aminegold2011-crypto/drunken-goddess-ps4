using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class DoorOpen : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Sprite Settings \ud83c\udfa8")]
	public Sprite originalSprite;

	public Sprite hoverSprite;

	[Header("Shop State Gate")]
	[Tooltip("When on, this door ignores hover and clicks before the massage (shopState 0). Works after the massage (1) and at night (2). Leave off for every other door")]
	[SerializeField]
	private bool onlyAfterMassage;

	private Image targetImage;

	private void Start()
	{
		Image component = GetComponent<Image>();
		targetImage = component;
		if (onlyAfterMassage)
		{
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			if (nowPlayer.shopState == 0)
			{
				targetImage.raycastTarget = false;
			}
		}
		Image image = targetImage;
		if (image.sprite != null)
		{
			Image image2 = targetImage;
			Texture2D texture = image2.sprite.texture;
			if (texture.isReadable)
			{
				targetImage.alphaHitTestMinimumThreshold = 0.1f;
			}
		}
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		if (targetImage != null && hoverSprite != null)
		{
			targetImage.sprite = hoverSprite;
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (targetImage != null && originalSprite != null)
		{
			targetImage.sprite = originalSprite;
		}
	}

	private void OnDisable()
	{
		if (targetImage != null && originalSprite != null)
		{
			targetImage.sprite = originalSprite;
		}
	}
}

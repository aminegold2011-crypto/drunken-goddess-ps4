using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class PointerOver2 : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Scale Settings")]
	public float hoverScale = 1.2f;

	private Vector3 originalScale;

	private Image targetImage;

	private void Start()
	{
		Image component = GetComponent<Image>();
		targetImage = component;
		Image image = targetImage;
		if (image.sprite != null)
		{
			Image image2 = targetImage;
			Texture2D texture = image2.sprite.texture;
			if (texture.isReadable)
			{
				targetImage.alphaHitTestMinimumThreshold = 0.01f;
			}
		}
	}

	private void Awake()
	{
		originalScale = base.transform.localScale;
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		originalScale = base.transform.localScale;
		base.transform.localScale = originalScale * hoverScale;
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		base.transform.localScale = originalScale;
	}

	private void OnDisable()
	{
		base.transform.localScale = originalScale;
	}
}

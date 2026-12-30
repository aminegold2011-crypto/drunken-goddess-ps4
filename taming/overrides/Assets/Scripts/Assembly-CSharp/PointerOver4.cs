using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class PointerOver4 : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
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
				targetImage.alphaHitTestMinimumThreshold = 0.1f;
			}
		}
	}

	private void Awake()
	{
		originalScale = base.transform.localScale;
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		Button component = GetComponent<Button>();
		if (component != null && component.enabled && component.interactable)
		{
			originalScale = base.transform.localScale;
			base.transform.localScale = originalScale * hoverScale;
		}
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

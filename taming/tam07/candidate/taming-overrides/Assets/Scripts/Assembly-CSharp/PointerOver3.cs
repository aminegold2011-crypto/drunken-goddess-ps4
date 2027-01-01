using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class PointerOver3 : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[Header("Scale Settings")]
	public float hoverScale = 1.2f;

	[Header("Objects To Scale")]
	public Transform[] targetObjects;

	private Vector3[] originalScales;

	private Image targetImage;

	private void Start()
	{
		Image component = GetComponent<Image>();
		targetImage = component;
		if (targetImage.sprite != null)
		{
			Texture2D texture = targetImage.sprite.texture;
			if (texture.isReadable)
			{
				targetImage.alphaHitTestMinimumThreshold = 0.01f;
			}
		}
	}

	private void Awake()
	{
		if (targetObjects == null || targetObjects.Length == 0)
		{
			targetObjects = new Transform[1] { base.transform };
		}
		originalScales = new Vector3[targetObjects.Length];
		for (int i = 0; i < targetObjects.Length; i++)
		{
			if (targetObjects[i] != null)
			{
				originalScales[i] = targetObjects[i].localScale;
			}
		}
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		for (int i = 0; i < targetObjects.Length; i++)
		{
			if (targetObjects[i] != null)
			{
				targetObjects[i].localScale = originalScales[i] * hoverScale;
			}
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		for (int i = 0; i < targetObjects.Length; i++)
		{
			if (targetObjects[i] != null)
			{
				targetObjects[i].localScale = originalScales[i];
			}
		}
	}

	private void OnDisable()
	{
		for (int i = 0; i < targetObjects.Length; i++)
		{
			if (targetObjects[i] != null)
			{
				targetObjects[i].localScale = originalScales[i];
			}
		}
	}
}

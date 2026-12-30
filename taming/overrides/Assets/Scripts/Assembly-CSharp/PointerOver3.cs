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
		Image image = targetImage;
		if (image != null && image.sprite != null)
		{
			Texture2D texture = image.sprite.texture;
			if (texture != null && texture.isReadable)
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
		if (targetObjects == null)
		{
			return;
		}
		for (int i = 0; i < targetObjects.Length; i++)
		{
			if (targetObjects[i] != null)
			{
				// HYPOTHESIS: Cpp2IL lost the Vector3 op_Multiply call; hoverScale is a
				// public serialized field ("Scale Settings") and originalScales holds the
				// pre-hover values, so hover scales each target by hoverScale.
				targetObjects[i].localScale = originalScales[i] * hoverScale;
			}
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		RestoreScales();
	}

	private void OnDisable()
	{
		RestoreScales();
	}

	private void RestoreScales()
	{
		if (targetObjects == null || originalScales == null)
		{
			return;
		}
		for (int i = 0; i < targetObjects.Length && i < originalScales.Length; i++)
		{
			if (targetObjects[i] != null)
			{
				targetObjects[i].localScale = originalScales[i];
			}
		}
	}
}

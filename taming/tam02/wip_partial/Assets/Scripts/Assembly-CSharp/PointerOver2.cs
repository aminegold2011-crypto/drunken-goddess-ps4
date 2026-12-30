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
		//IL_002b: Expected VT, but got F4
		Transform transform = base.transform;
		Vector3 localScale = transform.localScale;
		originalScale = (Vector3)localScale.x;
		_ = localScale.z;
	}

	public unsafe void OnPointerEnter(PointerEventData eventData)
	{
		//IL_002b: Expected VT, but got F4
		//IL_0057: Expected VT, but got Ref
		Transform transform = base.transform;
		Vector3 localScale = transform.localScale;
		originalScale = (Vector3)localScale.x;
		_ = localScale.z;
		Transform transform2 = base.transform;
		Vector3 vector = default;
		transform2.localScale = (Vector3)(&vector);
	}

	public unsafe void OnPointerExit(PointerEventData eventData)
	{
		//IL_001c: Expected VT, but got Ref
		Transform transform = base.transform;
		object obj = default;
		transform.localScale = (Vector3)(&obj);
	}

	private unsafe void OnDisable()
	{
		//IL_001c: Expected VT, but got Ref
		Transform transform = base.transform;
		object obj = default;
		transform.localScale = (Vector3)(&obj);
	}
}

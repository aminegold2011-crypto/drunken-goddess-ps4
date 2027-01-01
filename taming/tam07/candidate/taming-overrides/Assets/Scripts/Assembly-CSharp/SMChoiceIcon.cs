using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class SMChoiceIcon : MonoBehaviour, IPointerClickHandler, IEventSystemHandler, IPointerEnterHandler, IPointerExitHandler
{
	[SerializeField]
	private bool isSIcon;

	[SerializeField]
	private Color dimColor = new Color(1f, 1f, 1f, 0.4f);

	[SerializeField]
	private Color pulseDimColor = new Color(0.7f, 0.7f, 0.7f, 1f);

	[SerializeField]
	private float pulseSpeed = 3f;

	[SerializeField]
	private float pulseScaleMax = 1.08f;

	private Image image;

	private Button button;

	private RectTransform rectTransform;

	private Vector3 originalScale;

	private SMBarController controller;

	private bool clickable;

	private bool isHovering;

	private void Awake()
	{
		image = GetComponent<Image>();
		button = GetComponent<Button>();
		rectTransform = (RectTransform)base.transform;
		originalScale = rectTransform.localScale;
		controller = GetComponentInParent<SMBarController>();
	}

	public void SetClickable(bool value)
	{
		if (button != null)
		{
			button.interactable = value;
		}
		clickable = value;
		if (!value)
		{
			image.color = dimColor;
			rectTransform.localScale = originalScale;
		}
	}

	private void Update()
	{
		if (!clickable)
		{
			return;
		}
		if (!isHovering)
		{
			float num = Time.unscaledTime * pulseSpeed;
			float t = Mathf.Clamp01((Mathf.Sin(num) + 1f) * 0.5f);
			image.color = Color.Lerp(dimColor, pulseDimColor, t);
			rectTransform.localScale = originalScale * Mathf.Lerp(1f, pulseScaleMax, t);
		}
		else
		{
			image.color = pulseDimColor;
		}
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		isHovering = true;
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		isHovering = false;
	}

	public void OnPointerClick(PointerEventData eventData)
	{
		if (clickable)
		{
			controller.SelectPath(isSIcon);
		}
	}
}

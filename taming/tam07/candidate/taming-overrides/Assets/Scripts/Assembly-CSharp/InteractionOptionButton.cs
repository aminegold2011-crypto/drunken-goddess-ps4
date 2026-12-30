using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

// Recovered from Assembly-CSharp.dll (new baseline, run 52768422933) via ILSpy 11.3
// IL dump (RVA 0x1ad84 Setup, 0x1aef0 FitLabel, 0x1b340 OnPointerEnter, 0x1b3a0
// OnPointerExit, 0x1b400 OnPointerClick, 0x1b468 .ctor).
//
// Cpp2IL 1.0.9 could not resolve the IL2CPP unmanaged-memory loads used for the
// two Color field initializers (addresses 0x181F44C90 / 0x181F44CA0) and emitted
// invalid `(Color)(&obj)` casts for the Graphic.set_color calls. The color values
// below are the serialized values present on every recovered instance of this
// component (MenuOption.prefab, Lobby.unity x2): normalColor (1,1,1,0) and
// hoverColor (0.9372549, 0.6, 0.02745098, 1). Setup restores normalColor,
// OnPointerEnter applies hoverColor and OnPointerExit restores normalColor, which
// matches the field pair and the three pointer handlers in the recovered IL.
public class InteractionOptionButton : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler, IPointerClickHandler
{
	[SerializeField]
	private Image bgImage;

	[SerializeField]
	private Image iconImage;

	[SerializeField]
	private Text labelText;

	[SerializeField]
	private Color normalColor = new Color(1f, 1f, 1f, 0f);

	[SerializeField]
	private Color hoverColor = new Color(0.9372549f, 0.6f, 0.02745098f, 1f);

	private Action onClickAction;

	private int labelBaseSize = -1;

	public void Setup(string label, Sprite icon, Action onClick)
	{
		if (labelText != null)
		{
			labelText.text = label;
			FitLabel();
		}
		if (iconImage != null)
		{
			if (icon != null)
			{
				iconImage.sprite = icon;
				iconImage.gameObject.SetActive(true);
			}
			else
			{
				iconImage.gameObject.SetActive(false);
			}
		}
		if (bgImage != null)
		{
			bgImage.color = normalColor;
		}
		onClickAction = onClick;
	}

	private void FitLabel()
	{
		if (labelBaseSize < 0)
		{
			labelBaseSize = labelText.fontSize;
		}
		labelText.fontSize = labelBaseSize;
		labelText.horizontalOverflow = HorizontalWrapMode.Overflow;
		RectTransform parentRect = transform as RectTransform;
		RectTransform labelRect = labelText.rectTransform;
		float offset = labelRect.anchoredPosition.x - labelRect.pivot.x * labelRect.rect.width;
		float availableWidth = parentRect.rect.width - offset - 8f;
		float targetWidth = ((labelRect.rect.width > availableWidth) ? availableWidth : labelRect.rect.width);
		float preferredWidth = labelText.preferredWidth;
		if (targetWidth > 0f && preferredWidth > targetWidth)
		{
			int fontSize = Mathf.Max(10, (int)Math.Floor((double)labelBaseSize * (double)targetWidth / (double)preferredWidth));
			labelText.fontSize = fontSize;
		}
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		if (bgImage != null)
		{
			bgImage.color = hoverColor;
		}
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		if (bgImage != null)
		{
			bgImage.color = normalColor;
		}
	}

	public void OnPointerClick(PointerEventData eventData)
	{
		if (onClickAction != null)
		{
			onClickAction();
		}
	}
}

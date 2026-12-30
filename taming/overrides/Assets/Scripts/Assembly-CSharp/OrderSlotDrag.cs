using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class OrderSlotDrag : MonoBehaviour, IBeginDragHandler, IEventSystemHandler, IDragHandler, IEndDragHandler
{
	private int index;

	private RectTransform ghost;

	private Text sourceLabel;

	private Color sourceColor;

	private int dropIndex = -1;

	public void Init(int slotIndex)
	{
		index = slotIndex;
	}

	public void OnBeginDrag(PointerEventData eventData)
	{
		if (ActionOrderManager.Instance != null && ActionOrderManager.Instance.CanReorder(index))
		{
			sourceLabel = ActionOrderManager.Instance.GetOrderLabel(index);
			if (sourceLabel != null)
			{
				sourceColor = sourceLabel.color;
				BuildGhost();
				sourceLabel.color = new Color(sourceColor.r, sourceColor.g, sourceColor.b, 0.35f);
			}
		}
		eventData.pointerDrag = null;
	}

	public void OnDrag(PointerEventData eventData)
	{
		if (ghost == null)
		{
			return;
		}
		RectTransform parent = ghost.parent as RectTransform;
		if (parent == null)
		{
			return;
		}
		if (RectTransformUtility.ScreenPointToLocalPointInRectangle(parent, eventData.position, eventData.pressEventCamera, out var localPoint))
		{
			ghost.anchoredPosition = localPoint;
		}
		int num = ActionOrderManager.Instance.SlotIndexAt(eventData.position, eventData.pressEventCamera);
		if (num != dropIndex)
		{
			dropIndex = num;
			ActionOrderManager.Instance.ShowDropTarget(num);
		}
	}

	public void OnEndDrag(PointerEventData eventData)
	{
		if (!(ghost != null))
		{
			return;
		}
		UnityEngine.Object.Destroy(ghost.gameObject);
		ghost = null;
		ActionOrderManager.Instance.ShowDropTarget(-1);
		if (sourceLabel != null)
		{
			sourceLabel.color = sourceColor;
		}
		int num = ActionOrderManager.Instance.SlotIndexAt(eventData.position, eventData.pressEventCamera);
		dropIndex = -1;
		if (num >= 0 && ActionOrderManager.Instance.CanReorder(index))
		{
			ActionOrderManager.Instance.MoveSelected(index, num);
		}
	}

	private void OnDisable()
	{
		if (ghost != null)
		{
			UnityEngine.Object.Destroy(ghost.gameObject);
		}
		ghost = null;
		if (sourceLabel != null)
		{
			sourceLabel.color = sourceColor;
		}
	}

	private void BuildGhost()
	{
		Canvas canvas = GetComponentInParent<Canvas>();
		Transform parent = Letterbox16x9.ContentRoot(canvas.rootCanvas.transform);
		GameObject gameObject = new GameObject("OrderDragGhost", typeof(RectTransform), typeof(CanvasGroup), typeof(Image));
		ghost = gameObject.transform as RectTransform;
		ghost.SetParent(parent, false);
		ghost.SetAsLastSibling();
		ghost.pivot = new Vector2(0.5f, 0.5f);
		ghost.anchorMax = new Vector2(0.5f, 0.5f);
		ghost.anchorMin = new Vector2(0.5f, 0.5f);
		RectTransform sourceRect = base.transform as RectTransform;
		Rect rect = sourceRect.rect;
		ghost.sizeDelta = new Vector2(rect.width, rect.height);
		CanvasGroup component = gameObject.GetComponent<CanvasGroup>();
		component.blocksRaycasts = false;
		component.alpha = 0.9f;
		Image image = gameObject.GetComponent<Image>();
		RoundedSprite.Apply(image, 12f, false);
		image.color = new Color32(244, 218, 184, 255);
		GameObject labelObject = new GameObject("Label", typeof(RectTransform), typeof(Text));
		RectTransform labelRect = labelObject.transform as RectTransform;
		labelRect.SetParent(ghost, false);
		labelRect.anchorMin = new Vector2(0.5f, 0.5f);
		labelRect.anchorMax = new Vector2(0.5f, 0.5f);
		labelRect.offsetMax = Vector2.zero;
		labelRect.offsetMin = Vector2.zero;
		Text label = labelObject.GetComponent<Text>();
		label.font = sourceLabel.font;
		label.fontSize = sourceLabel.fontSize;
		label.fontStyle = sourceLabel.fontStyle;
		label.alignment = TextAnchor.MiddleCenter;
		label.horizontalOverflow = HorizontalWrapMode.Overflow;
		label.color = sourceColor;
		label.text = sourceLabel.text;
	}

	public OrderSlotDrag()
	{
		dropIndex = -1;
	}
}

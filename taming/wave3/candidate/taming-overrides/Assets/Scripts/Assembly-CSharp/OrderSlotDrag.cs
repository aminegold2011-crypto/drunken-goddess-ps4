using System;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

// Reconstructed from the recovered Assembly-CSharp IL for OrderSlotDrag
// (ilspycmd -il dump: Init RVA 0x813a4, OnBeginDrag 0x813bc, OnDrag 0x814e8,
// OnEndDrag 0x817dc, OnDisable 0x81938, BuildGhost 0x819f0, .ctor 0x82890;
// ILSpy 11.3.0.10298 decompilation).
//
// HYPOTHESIS ledger (Cpp2IL lift losses):
//  - OnBeginDrag: sourceLabel.color is assigned a colour built from the
//    uninitialised lifted temp after BuildGhost(); reconstructed as the picked
//    label's RGB with alpha 0.35f (ghost is semi-transparent 0.9f and the
//    original colour is restored in OnEndDrag/OnDisable, hence a dimmed copy).
//  - OnDrag: screenPosition for both RectTransformUtility and SlotIndexAt was
//    an unassigned Vector2 local; restored as eventData.position. Parent cast
//    via the lifted GetType check is restored as `(RectTransform)ghost.parent`.
//  - OnEndDrag: eventData.position was likewise an unassigned Vector2 local.
//  - BuildGhost: GameObject is built with RectTransform, CanvasGroup and Image;
//    CanvasGroup.blocksRaycasts=false, alpha=0.9f; Image colour is a packed
//    Color32(255,184,218,244) (lift lost the byte unpacking for r/g/b) and
//    RoundedSprite.Apply(image, 12f, ringOnly:false). Ghost rect copies the
//    RectTransform.rect width/height of this component. The Label child uses
//    stretch anchors (0,0)-(1,1) with zero offsets (lift collapsed both
//    Vector2 constants into one temp) and copies font/fontSize/fontStyle,
//    alignment MiddleCenter, horizontalOverflow Overflow, colour sourceColor
//    and text from sourceLabel (last two calls were lifted as indirect
//    Component.get_text / Text.set_text).
public class OrderSlotDrag : MonoBehaviour, IBeginDragHandler, IDragHandler, IEndDragHandler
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
			Text orderLabel = ActionOrderManager.Instance.GetOrderLabel(index);
			sourceLabel = orderLabel;
			if (sourceLabel != null)
			{
				sourceColor = sourceLabel.color;
				BuildGhost();
				sourceLabel.color = new Color(sourceColor.r, sourceColor.g, sourceColor.b, 0.35f);
				eventData.pointerDrag = null;
				return;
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
		if (eventData == null)
		{
			return;
		}
		RectTransform parent = (RectTransform)ghost.parent;
		if (RectTransformUtility.ScreenPointToLocalPointInRectangle(parent, eventData.position, eventData.pressEventCamera, out Vector2 localPoint))
		{
			ghost.anchoredPosition = localPoint;
		}
		if (ActionOrderManager.Instance != null)
		{
			int num = ActionOrderManager.Instance.SlotIndexAt(eventData.position, eventData.pressEventCamera);
			if (num != dropIndex)
			{
				dropIndex = num;
				ActionOrderManager.Instance.ShowDropTarget(num);
			}
		}
	}

	public void OnEndDrag(PointerEventData eventData)
	{
		if (!(ghost != null))
		{
			return;
		}
		Destroy(ghost.gameObject);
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
			Destroy(ghost.gameObject);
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
		Canvas rootCanvas = canvas.rootCanvas;
		Transform contentRoot = Letterbox16x9.ContentRoot(rootCanvas.transform);
		GameObject gameObject = new GameObject("OrderDragGhost", typeof(RectTransform), typeof(CanvasGroup), typeof(Image));
		ghost = (RectTransform)gameObject.transform;
		ghost.SetParent(contentRoot, worldPositionStays: false);
		ghost.SetAsLastSibling();
		Vector2 center = new Vector2(0.5f, 0.5f);
		ghost.pivot = center;
		ghost.anchorMax = center;
		ghost.anchorMin = center;
		Rect sourceRect = ((RectTransform)base.transform).rect;
		ghost.sizeDelta = new Vector2(sourceRect.width, sourceRect.height);
		CanvasGroup component = gameObject.GetComponent<CanvasGroup>();
		component.blocksRaycasts = false;
		component.alpha = 0.9f;
		Image component2 = gameObject.GetComponent<Image>();
		RoundedSprite.Apply(component2, 12f, ringOnly: false);
		component2.color = new Color32(255, 184, 218, 244);
		GameObject gameObject2 = new GameObject("Label", typeof(RectTransform), typeof(Text));
		RectTransform rectTransform = (RectTransform)gameObject2.transform;
		rectTransform.SetParent(ghost, worldPositionStays: false);
		rectTransform.anchorMin = Vector2.zero;
		rectTransform.anchorMax = Vector2.one;
		rectTransform.offsetMax = Vector2.zero;
		rectTransform.offsetMin = Vector2.zero;
		Text component3 = gameObject2.GetComponent<Text>();
		if (sourceLabel != null && component3 != null)
		{
			component3.font = sourceLabel.font;
			component3.fontSize = sourceLabel.fontSize;
			component3.fontStyle = sourceLabel.fontStyle;
			component3.alignment = TextAnchor.MiddleCenter;
			component3.horizontalOverflow = HorizontalWrapMode.Overflow;
			component3.color = sourceColor;
			component3.text = sourceLabel.text;
		}
	}
}

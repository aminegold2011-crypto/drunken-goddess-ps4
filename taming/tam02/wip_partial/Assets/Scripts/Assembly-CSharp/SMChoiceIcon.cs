using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

public class SMChoiceIcon : MonoBehaviour, IPointerClickHandler, IEventSystemHandler, IPointerEnterHandler, IPointerExitHandler
{
	[SerializeField]
	private bool isSIcon;

	[SerializeField]
	private Color dimColor;

	[SerializeField]
	private Color pulseDimColor;

	[SerializeField]
	private float pulseSpeed;

	[SerializeField]
	private float pulseScaleMax;

	private Image image;

	private Button button;

	private RectTransform rectTransform;

	private Vector3 originalScale;

	private SMBarController controller;

	private bool clickable;

	private bool isHovering;

	private void Awake()
	{
		//IL_014b: Expected I, but got Obj
		//IL_00d2: Unknown result type (might be due to invalid IL or missing references)
		//IL_00d7: Expected I, but got Unknown
		//IL_01b5: Expected I, but got Obj
		//IL_0114: Expected VT, but got F4
		Image component = GetComponent<Image>();
		image = component;
		Button component2 = GetComponent<Button>();
		button = component2;
		Transform transform = base.transform;
		nint num;
		NullReferenceException ex;
		if ((object)transform == null)
		{
			rectTransform = null;
		}
		else
		{
			bool flag = (object)transform.GetType() != typeof(RectTransform);
			Transform transform2 = null;
			if (!flag)
			{
				transform2 = transform;
			}
			if ((object)transform2 == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				num = (nint)transform;
				goto IL_01c3;
			}
			rectTransform = (RectTransform)transform2;
			bool flag2 = (object)transform.GetType() != typeof(RectTransform);
			Transform transform3 = null;
			if (!flag2)
			{
				transform3 = transform;
			}
			bool flag3 = (object)transform3 == null;
			ex = (NullReferenceException)(object)transform;
			num = (nint)typeof(RectTransform);
			if (flag3)
			{
				goto IL_01d2;
			}
		}
		num = (nint)(this + 96);
		if ((object)rectTransform != null)
		{
			Vector3 localScale = rectTransform.localScale;
			originalScale = (Vector3)localScale.x;
			_ = localScale.z;
			SMBarController componentInParent = GetComponentInParent<SMBarController>();
			controller = componentInParent;
			return;
		}
		goto IL_01c3;
		IL_01d2:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		return;
		IL_01c3:
		ex = new NullReferenceException();
		goto IL_01d2;
	}

	public unsafe void SetClickable(bool value)
	{
		//IL_006a: Expected VT, but got Ref
		//IL_007e: Expected VT, but got Ref
		if (button != null)
		{
			button.interactable = value;
		}
		clickable = value;
		if (!value)
		{
			Color color = default;
			image.color = (Color)(&color);
			rectTransform.localScale = (Vector3)(&color);
		}
	}

	private unsafe void Update()
	{
		//IL_0144: Expected VT, but got Ref
		//IL_00de: Expected VT, but got Ref
		//IL_0130: Expected VT, but got Ref
		if (!clickable)
		{
			return;
		}
		Vector3 vector = default;
		if (!isHovering)
		{
			float unscaledTime = Time.unscaledTime;
			float num = unscaledTime * pulseSpeed;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
			float num2 = num + 1f;
			float num3 = num2 * 0.5f;
			if (0f > num3 || !(num3 > 1f))
			{
			}
			image.color = (Color)(&vector);
			if (0f > num3 || num3 > 1f)
			{
			}
			rectTransform.localScale = (Vector3)(&vector);
		}
		else
		{
			image.color = (Color)(&vector);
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

	public SMChoiceIcon()
	{
		//IL_0012: Expected VT, but got I
		//IL_002f: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F456B0]");
		dimColor = (Color)0;
		pulseSpeed = 3f;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45790]");
		pulseDimColor = (Color)0;
		pulseScaleMax = 1.08f;
	}
}

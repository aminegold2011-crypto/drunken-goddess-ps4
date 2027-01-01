using System;
using System.Collections;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

// tam13 helper override (agent-15). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   ButtonHoverScale::SetSelectable (RVA 0xb5b9c), SetHoverScale (0xb5bb4), Awake (0xb5bcc),
//   Update (0xb5c38), OnDisable (0xb5e60), OnPointerEnter (0xb5ee0), OnPointerExit (0xb5ef8),
//   ScaleTo (0xb5f10), IsInteractable (0xb5f70), .ctor (0xb5ff8),
//   <ScaleTo>d__14::MoveNext (0x1e147c).
// Awake caches rectTransform = GetComponent<RectTransform>() and stores localScale in
// originalScale/currentTarget. Update targets originalScale * hoverScale while hovering over an
// interactable control (selectable == null or selectable.interactable) and originalScale otherwise;
// when the target changes beyond the epsilon it restarts ScaleTo. OnDisable snaps localScale back
// to originalScale. OnPointerEnter/Exit only toggle isHovering.
// HYPOTHESIS: the lifted stub Vector3/float vector math sites are restored to their Unity
// equivalents: target = originalScale * hoverScale, distance test = (target - currentTarget).
// sqrMagnitude > 9.9999994E-11f (1e-5f squared), and ScaleTo linearly interpolates localScale
// over 0.05s using Time.deltaTime with Mathf.Clamp01(timer / 0.05f) and Vector3.Lerp.
// The Selectable private field m_Interactable reads are restored to the public
// Selectable.interactable property. Unity fake-null/NullReferenceException lifting artifacts
// are omitted; ScaleTo's IEnumerator is written as an iterator (compiler-generated state machine).
[RequireComponent(typeof(RectTransform))]
public class ButtonHoverScale : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	[SerializeField]
	public Selectable selectable;

	[SerializeField]
	public float hoverScale = 1.1f;

	private RectTransform rectTransform;

	private Vector3 originalScale;

	private Vector3 currentTarget;

	private Coroutine scaleCoroutine;

	private bool isHovering;

	public void SetSelectable(Selectable target)
	{
		selectable = target;
	}

	public void SetHoverScale(float scale)
	{
		hoverScale = scale;
	}

	private void Awake()
	{
		rectTransform = GetComponent<RectTransform>();
		originalScale = rectTransform.localScale;
		currentTarget = originalScale;
	}

	private void Update()
	{
		Vector3 target = originalScale;
		if (isHovering && IsInteractable())
		{
			target = originalScale * hoverScale;
		}
		if ((target - currentTarget).sqrMagnitude > 9.9999994E-11f)
		{
			currentTarget = target;
			if (scaleCoroutine != null)
			{
				StopCoroutine(scaleCoroutine);
			}
			scaleCoroutine = StartCoroutine(ScaleTo(target));
		}
	}

	private void OnDisable()
	{
		isHovering = false;
		scaleCoroutine = null;
		if (rectTransform != null)
		{
			rectTransform.localScale = originalScale;
			currentTarget = originalScale;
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

	private IEnumerator ScaleTo(Vector3 target)
	{
		Vector3 start = rectTransform.localScale;
		float timer = 0f;
		while (timer < 0.05f)
		{
			timer += Time.deltaTime;
			float t = Mathf.Clamp01(timer / 0.05f);
			rectTransform.localScale = Vector3.Lerp(start, target, t);
			yield return null;
		}
		rectTransform.localScale = target;
	}

	private bool IsInteractable()
	{
		if (selectable == null)
		{
			return true;
		}
		return selectable.interactable;
	}
}

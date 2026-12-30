using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace Reception.UI
{
	public class HoverHintIcon : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
	{
		[Tooltip("Object shown only while hovering (hint Text alone, or a panel with background)")]
		public GameObject hintRoot;

		[Tooltip("Icon Graphic (Image/Text). Leave empty to auto-find on this object")]
		public Graphic iconGraphic;

		[Header("Alpha")]
		[Range(0f, 1f)]
		public float normalAlpha;

		[Range(0f, 1f)]
		public float hoverAlpha;

		[Header("Attract Pulse (until first hover)")]
		[Tooltip("Pulse target color — blends back and forth between the base color and this")]
		public Color attractColor;

		[Tooltip("Duration of one pulse cycle (seconds)")]
		public float attractCycleSeconds;

		private Color baseColor;

		private bool attractDone;

		private bool hovering;

		private void Start()
		{
			//IL_0093: Expected VT, but got F4
			if (iconGraphic == null)
			{
				Graphic component = GetComponent<Graphic>();
				iconGraphic = component;
			}
			if (iconGraphic != null)
			{
				baseColor = (Color)iconGraphic.color.r;
			}
			if (hintRoot != null)
			{
				hintRoot.SetActive(value: false);
			}
			ApplyIdleColor();
		}

		private unsafe void Update()
		{
			//IL_00be: Expected VT, but got Ref
			if (!attractDone && !hovering && iconGraphic != null)
			{
				float time = Time.time;
				bool flag = 0.1f > attractCycleSeconds;
				float num = 0.1f;
				if (!flag)
				{
					num = attractCycleSeconds;
				}
				float num2 = time * (float)Math.PI;
				float num3 = num2 + num2;
				float num4 = num3 / num;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
				float num5 = num4 + 1f;
				float num6 = num5 * 0.5f;
				if (0f > num6 || num6 > 1f)
				{
				}
				object obj = default;
				iconGraphic.color = (Color)(&obj);
			}
		}

		public unsafe void OnPointerEnter(PointerEventData eventData)
		{
			//IL_0080: Expected VT, but got Ref
			attractDone = true;
			if (hintRoot != null)
			{
				hintRoot.SetActive(value: true);
			}
			if (iconGraphic != null)
			{
				object obj = default;
				iconGraphic.color = (Color)(&obj);
			}
		}

		public void OnPointerExit(PointerEventData eventData)
		{
			hovering = false;
			if (hintRoot != null)
			{
				hintRoot.SetActive(value: false);
			}
			ApplyIdleColor();
		}

		private void OnDisable()
		{
			if (hintRoot != null)
			{
				hintRoot.SetActive(value: false);
			}
		}

		private unsafe void ApplyIdleColor()
		{
			//IL_0032: Expected VT, but got Ref
			if (iconGraphic != null)
			{
				object obj = default;
				iconGraphic.color = (Color)(&obj);
			}
		}

		public HoverHintIcon()
		{
			//IL_0012: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44E50]");
			attractColor = (Color)0;
			normalAlpha = 0.45f;
			hoverAlpha = 1f;
			attractCycleSeconds = 1.2f;
		}
	}
}

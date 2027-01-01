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
		public float normalAlpha = 0.45f;

		[Range(0f, 1f)]
		public float hoverAlpha = 1f;

		[Header("Attract Pulse (until first hover)")]
		[Tooltip("Pulse target color — blends back and forth between the base color and this")]
		public Color attractColor = new Color(1f, 0.85f, 0.3f, 1f);

		[Tooltip("Duration of one pulse cycle (seconds)")]
		public float attractCycleSeconds = 1.2f;

		private Color baseColor;

		private bool attractDone;

		private bool hovering;

		private void Start()
		{
			if (iconGraphic == null)
			{
				iconGraphic = GetComponent<Graphic>();
			}
			if (iconGraphic != null)
			{
				baseColor = iconGraphic.color;
			}
			if (hintRoot != null)
			{
				hintRoot.SetActive(false);
			}
			ApplyIdleColor();
		}

		private void Update()
		{
			if (!attractDone && !hovering && iconGraphic != null)
			{
				float cycle = Mathf.Max(0.1f, attractCycleSeconds);
				float t = (Mathf.Sin(Time.time * 2f * Mathf.PI / cycle) + 1f) * 0.5f;
				t = Mathf.Clamp01(t);
				iconGraphic.color = Color.Lerp(baseColor, attractColor, t);
			}
		}

		public void OnPointerEnter(PointerEventData eventData)
		{
			hovering = true;
			attractDone = true;
			if (hintRoot != null)
			{
				hintRoot.SetActive(true);
			}
			if (iconGraphic != null)
			{
				Color color = baseColor;
				color.a = hoverAlpha;
				iconGraphic.color = color;
			}
		}

		public void OnPointerExit(PointerEventData eventData)
		{
			hovering = false;
			if (hintRoot != null)
			{
				hintRoot.SetActive(false);
			}
			ApplyIdleColor();
		}

		private void OnDisable()
		{
			if (hintRoot != null)
			{
				hintRoot.SetActive(false);
			}
		}

		private void ApplyIdleColor()
		{
			if (iconGraphic != null)
			{
				Color color = baseColor;
				color.a = normalAlpha;
				iconGraphic.color = color;
			}
		}
	}
}

using UnityEngine;

namespace TMPro.Examples
{
	public class TMP_UiFrameRateCounter : MonoBehaviour
	{
		public enum FpsCounterAnchorPositions
		{
			TopLeft = 0,
			BottomLeft = 1,
			TopRight = 2,
			BottomRight = 3
		}

		public float UpdateInterval = 5f;

		private float m_LastInterval;

		private int m_Frames;

		public FpsCounterAnchorPositions AnchorPosition = FpsCounterAnchorPositions.TopRight;

		private string htmlColorTag;

		private const string fpsLabel = "{0:2}</color> <#8080ff>FPS \n<#FF8000>{1:2} <#8080ff>MS";

		private TextMeshProUGUI m_TextMeshPro;

		private RectTransform m_frameCounter_transform;

		private FpsCounterAnchorPositions last_AnchorPosition;

		private void Awake()
		{
			if (!enabled)
			{
				return;
			}
			Application.targetFrameRate = 1000;
			GameObject gameObject = new GameObject("Frame Counter");
			m_frameCounter_transform = gameObject.AddComponent<RectTransform>();
			m_frameCounter_transform.SetParent(transform, worldPositionStays: false);
			m_TextMeshPro = gameObject.AddComponent<TextMeshProUGUI>();
			m_TextMeshPro.font = Resources.Load<TMP_FontAsset>("Fonts & Materials/LiberationSans SDF");
			m_TextMeshPro.fontSharedMaterial = Resources.Load<Material>("Fonts & Materials/LiberationSans SDF - Overlay");
			m_TextMeshPro.textWrappingMode = TextWrappingModes.NoWrap;
			m_TextMeshPro.fontSize = 36f;
			m_TextMeshPro.isOverlay = true;
			Set_FrameCounter_Position(AnchorPosition);
			last_AnchorPosition = AnchorPosition;
		}

		private void Start()
		{
			m_LastInterval = Time.realtimeSinceStartup;
			m_Frames = 0;
		}

		private void Update()
		{
			if (AnchorPosition != last_AnchorPosition)
			{
				Set_FrameCounter_Position(AnchorPosition);
			}
			m_Frames++;
			last_AnchorPosition = AnchorPosition;
			float timeNow = Time.realtimeSinceStartup;
			if (timeNow > m_LastInterval + UpdateInterval)
			{
				float elapsed = timeNow - m_LastInterval;
				float fps = (float)m_Frames / elapsed;
				float ms = 1000f / Mathf.Max(fps, 0.00001f);
				if (fps > 30f)
				{
					htmlColorTag = "<color=yellow>";
				}
				else if (fps < 10f)
				{
					htmlColorTag = "<color=red>";
				}
				else
				{
					htmlColorTag = "<color=green>";
				}
				m_TextMeshPro.SetText(htmlColorTag + fpsLabel, fps, ms);
				m_LastInterval = timeNow;
				m_Frames = 0;
			}
		}

		private void Set_FrameCounter_Position(FpsCounterAnchorPositions anchor_position)
		{
			switch (anchor_position)
			{
			case FpsCounterAnchorPositions.TopLeft:
				SetAnchor(TextAlignmentOptions.TopLeft, new Vector2(0f, 1f));
				break;
			case FpsCounterAnchorPositions.BottomLeft:
				SetAnchor(TextAlignmentOptions.BottomLeft, new Vector2(0f, 0f));
				break;
			case FpsCounterAnchorPositions.TopRight:
				SetAnchor(TextAlignmentOptions.TopRight, new Vector2(1f, 1f));
				break;
			case FpsCounterAnchorPositions.BottomRight:
				SetAnchor(TextAlignmentOptions.BottomRight, new Vector2(1f, 0f));
				break;
			}
		}

		private void SetAnchor(TextAlignmentOptions alignment, Vector2 anchor)
		{
			m_TextMeshPro.alignment = alignment;
			m_frameCounter_transform.pivot = anchor;
			m_frameCounter_transform.anchorMin = anchor;
			m_frameCounter_transform.anchorMax = anchor;
			m_frameCounter_transform.anchoredPosition = anchor;
		}
	}
}

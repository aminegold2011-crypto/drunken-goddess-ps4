using UnityEngine;

// tam13 helper override (agent-11). Reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   TMP_UiFrameRateCounter::Awake (RVA 0xc3960), Start (0xc3ac8), Update (0xc3af4),
//   Set_FrameCounter_Position (0xc3d04), .ctor (0xc3f34).
// Awake/Start/Update follow the lifted IL directly: enabled guard, targetFrameRate 1000,
// "Frame Counter" GameObject with RectTransform + TextMeshProUGUI, font/material Resources.Load,
// NoWrap, fontSize 36, isOverlay, Set_FrameCounter_Position(AnchorPosition). Update:
// re-anchor on change, m_Frames++, last_AnchorPosition = AnchorPosition, on elapsed
// interval compute fps = m_Frames / (now - m_LastInterval) and ms = 1000f / max(fps, 0.00001f),
// pick the colour tag (game IL: fps > 30f -> yellow, fps < 10f -> red, else green),
// SetText(tag + fpsLabel, fps, ms), then m_LastInterval = now and m_Frames = 0.
// HYPOTHESIS: the lifted IL lost the float constants in the colour test and Mathf.Max
// (folded to "Unmanaged memory load" placeholders + constant 0); restored 30f, 10f and
// 0.00001f from the sibling TMP_FrameRateCounter.cs in the same recovered tree and the
// public TextMesh Pro example. The lifted Set_FrameCounter_Position collapsed every
// new Vector2(...) argument into one uninitialized local; the per-anchor pivot /
// anchorMin / anchorMax / anchoredPosition values are restored from the public TMP
// example (pivot 0,1 / 0,0 / 1,1 / 1,0; anchors 0.01/0.99 vs 0.99/0.01; anchoredPosition
// 0,1 / 0,0 / 1,1 / 1,0) matching the four surviving enum switch targets
// (alignment 257 TopLeft, 1025 BottomLeft, 260 TopRight, 1028 BottomRight).
namespace TMPro.Examples
{
	public class TMP_UiFrameRateCounter : MonoBehaviour
	{
		public enum FpsCounterAnchorPositions
		{
			TopLeft,
			BottomLeft,
			TopRight,
			BottomRight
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
			if (!base.enabled)
			{
				return;
			}
			Application.targetFrameRate = 1000;
			GameObject gameObject = new GameObject("Frame Counter");
			m_frameCounter_transform = gameObject.AddComponent<RectTransform>();
			m_frameCounter_transform.SetParent(base.transform, false);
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
			float realtimeSinceStartup = Time.realtimeSinceStartup;
			if (realtimeSinceStartup > m_LastInterval + UpdateInterval)
			{
				float num = realtimeSinceStartup - m_LastInterval;
				float num2 = (float)m_Frames / num;
				float arg = 1000f / Mathf.Max(num2, 0.00001f);
				if (num2 > 30f)
				{
					htmlColorTag = "<color=yellow>";
				}
				else if (num2 < 10f)
				{
					htmlColorTag = "<color=red>";
				}
				else
				{
					htmlColorTag = "<color=green>";
				}
				m_TextMeshPro.SetText(htmlColorTag + "{0:2}</color> <#8080ff>FPS \n<#FF8000>{1:2} <#8080ff>MS", num2, arg);
				m_LastInterval = realtimeSinceStartup;
				m_Frames = 0;
			}
		}

		private void Set_FrameCounter_Position(FpsCounterAnchorPositions anchor_position)
		{
			switch (anchor_position)
			{
			case FpsCounterAnchorPositions.TopLeft:
				m_TextMeshPro.alignment = TextAlignmentOptions.TopLeft;
				m_frameCounter_transform.pivot = new Vector2(0f, 1f);
				m_frameCounter_transform.anchorMin = new Vector2(0.01f, 0.99f);
				m_frameCounter_transform.anchorMax = new Vector2(0.01f, 0.99f);
				m_frameCounter_transform.anchoredPosition = new Vector2(0f, 1f);
				break;
			case FpsCounterAnchorPositions.BottomLeft:
				m_TextMeshPro.alignment = TextAlignmentOptions.BottomLeft;
				m_frameCounter_transform.pivot = new Vector2(0f, 0f);
				m_frameCounter_transform.anchorMin = new Vector2(0.01f, 0.01f);
				m_frameCounter_transform.anchorMax = new Vector2(0.01f, 0.01f);
				m_frameCounter_transform.anchoredPosition = new Vector2(0f, 0f);
				break;
			case FpsCounterAnchorPositions.TopRight:
				m_TextMeshPro.alignment = TextAlignmentOptions.TopRight;
				m_frameCounter_transform.pivot = new Vector2(1f, 1f);
				m_frameCounter_transform.anchorMin = new Vector2(0.99f, 0.99f);
				m_frameCounter_transform.anchorMax = new Vector2(0.99f, 0.99f);
				m_frameCounter_transform.anchoredPosition = new Vector2(1f, 1f);
				break;
			case FpsCounterAnchorPositions.BottomRight:
				m_TextMeshPro.alignment = TextAlignmentOptions.BottomRight;
				m_frameCounter_transform.pivot = new Vector2(1f, 0f);
				m_frameCounter_transform.anchorMin = new Vector2(0.99f, 0.01f);
				m_frameCounter_transform.anchorMax = new Vector2(0.99f, 0.01f);
				m_frameCounter_transform.anchoredPosition = new Vector2(1f, 0f);
				break;
			}
		}
	}
}

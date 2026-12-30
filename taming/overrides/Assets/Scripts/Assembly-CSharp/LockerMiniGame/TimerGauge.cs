using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	public class TimerGauge : MonoBehaviour
	{
		[Tooltip("Area that holds the cells")]
		public RectTransform cellArea;

		[Tooltip("Plain white sprite used for the fills")]
		public Sprite fillSprite;

		[Header("Colors")]
		public Color firstCellColor;

		public Color lastCellColor;

		public Color dividerColor;

		public float dividerWidth;

		[HideInInspector]
		public List<Image> fills;

		public int CellCount
		{
			get
			{
				return fills.Count;
			}
		}

		public unsafe void Build(int count)
		{
			if (cellArea == null)
			{
				return;
			}
			for (int i = cellArea.childCount - 1; i >= 0; i--)
			{
				GameObject go = cellArea.GetChild(i).gameObject;
				if (Application.isPlaying)
				{
					UnityEngine.Object.Destroy(go);
				}
				else
				{
					UnityEngine.Object.DestroyImmediate(go);
				}
			}
			if (fills == null)
			{
				return;
			}
			// HYPOTHESIS: Cpp2IL mangled the list reset to an unmanaged-memory load; clearing
			// the cached fills before rebuilding is required so Add does not duplicate cells.
			fills.Clear();
			if (count > 0)
			{
				for (int j = 0; j < count; j++)
				{
					GameObject gameObject = new GameObject("Cell" + (j + 1).ToString(), typeof(RectTransform), typeof(Image));
					RectTransform rectTransform = gameObject.transform as RectTransform;
					if (!(rectTransform != null))
					{
						continue;
					}
					rectTransform.SetParent(cellArea, worldPositionStays: false);
					// Layout values confirmed against the pre-built Cell1..Cell6 in LockerMiniGame.unity.
					float xMin = (float)j / (float)count;
					float xMax = (float)(j + 1) / (float)count;
					rectTransform.anchorMin = new Vector2(xMin, 0f);
					rectTransform.anchorMax = new Vector2(xMax, 1f);
					rectTransform.offsetMax = Vector2.zero;
					rectTransform.offsetMin = Vector2.zero;
					Image component = gameObject.GetComponent<Image>();
					if (!(component != null))
					{
						continue;
					}
					component.sprite = fillSprite;
					component.type = Image.Type.Filled;
					component.fillMethod = Image.FillMethod.Horizontal;
					component.fillOrigin = 0;
					component.fillAmount = 0f;
					component.raycastTarget = false;
					Color color;
					if (count > 1)
					{
						float t = (float)j / (float)(count - 1);
						if (0f > t)
						{
							t = 0f;
						}
						else if (t > 1f)
						{
							t = 1f;
						}
						// Colors confirmed against Cell1..Cell6 in LockerMiniGame.unity (Color.Lerp(first,last,t)).
						color = Color.Lerp(firstCellColor, lastCellColor, t);
					}
					else
					{
						color = firstCellColor;
					}
					component.color = color;
					fills.Add(component);
				}
			}
			if (count <= 1)
			{
				return;
			}
			for (int k = 0; k < count - 1; k++)
			{
				GameObject gameObject2 = new GameObject("Divider" + (k + 1).ToString(), typeof(RectTransform), typeof(Image));
				RectTransform rectTransform2 = gameObject2.transform as RectTransform;
				if (!(rectTransform2 != null))
				{
					continue;
				}
				rectTransform2.SetParent(cellArea, worldPositionStays: false);
				// Layout values confirmed against the pre-built Divider1..Divider5 in LockerMiniGame.unity.
				float x = (float)(k + 1) / (float)count;
				rectTransform2.anchorMin = new Vector2(x, -0.2f);
				rectTransform2.anchorMax = new Vector2(x, 1.2f);
				rectTransform2.sizeDelta = new Vector2(dividerWidth, 0f);
				rectTransform2.anchoredPosition = Vector2.zero;
				rectTransform2.localRotation = Quaternion.Euler(0f, 0f, ((k & 1) != 0) ? (-1.5f) : 1.5f);
				Image component2 = gameObject2.GetComponent<Image>();
				if (!(component2 != null))
				{
					continue;
				}
				component2.color = dividerColor;
				component2.raycastTarget = false;
			}
		}

		public void SetTime(float elapsed, float[] stageEnds)
		{
			if (stageEnds == null)
			{
				return;
			}
			if (fills.Count != stageEnds.Length || (fills.Count > 0 && fills[0] == null))
			{
				Build(stageEnds.Length);
			}
			float start = 0f;
			// HYPOTHESIS: Cpp2IL emitted "num2++; num = stageEnds[num2]" (which would index past
			// the end of stageEnds on the final iteration, since fills.Count == stageEnds.Length);
			// restored to the natural per-iteration read of stageEnds[i] before i++.
			for (int i = 0; i < fills.Count; i++)
			{
				float length = stageEnds[i] - start;
				if (0.0001f > length)
				{
					length = 0.0001f;
				}
				Image image = fills[i];
				float fill = (elapsed - start) / length;
				if (0f > fill)
				{
					fill = 0f;
				}
				else if (fill > 1f)
				{
					fill = 1f;
				}
				image.fillAmount = fill;
				start = stageEnds[i];
			}
		}

		public TimerGauge()
		{
			Color color = default(Color);
			firstCellColor = color;
			lastCellColor = color;
			dividerWidth = 3f;
			dividerColor = color;
			fills = new List<Image>();
		}
	}
}

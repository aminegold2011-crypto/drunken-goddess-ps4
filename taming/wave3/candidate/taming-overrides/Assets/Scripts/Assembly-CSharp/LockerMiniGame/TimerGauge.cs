using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	// Reconstructed from the recovered Assembly-CSharp IL for LockerMiniGame.TimerGauge
	// (ilspycmd -il dump: get_CellCount RVA 0x1435b4, Build RVA 0x143608,
	// SetTime RVA 0x144580, .ctor RVA 0x1447d0; ILSpy 11.3.0.10298 decompilation).
	// Public fields, method set and lifted constants follow the recovered IL.
	//
	// HYPOTHESIS ledger (Cpp2IL lift losses):
	//  - CellCount: the lift spills List<T>._size (inlined get_Count) and emits an
	//    explicit NullReferenceException on a null fills list; reconstructed as
	//    fills.Count.
	//  - Build child cleanup: DestroyImmediate/Destroy are selected on
	//    Application.isPlaying (the lifted bool guard was scrambled).
	//  - Build layout: anchorMin/anchorMax/offsetMax/offsetMin/sizeDelta and
	//    anchoredPosition were all lifted from one unresolved default(Vector2)
	//    local ("Unmanaged memory load ... Vector2" + static-field marker), so the
	//    original rect geometry constants are IL-loss; zero vectors are used.
	//  - Cell Image: type=Filled(3), fillMethod=Horizontal(0), fillOrigin=0,
	//    fillAmount=0 and raycastTarget=false are exact lifted constants; sprite is
	//    fillSprite.
	//  - Cell colour: firstCellColor when count<=1, otherwise linear blend towards
	//    lastCellColor with clamped i/(count-1) (Color.Lerp; the lift inlined the
	//    per-component math).
	//  - Divider rotation: +/-1.5 degrees alternating on i%2, multiplied by
	//    PI/180 (0.017453292) and passed to Quaternion.Internal_FromEulerRad;
	//    reconstructed as Quaternion.Euler(0, 0, angle). Divider Image only sets
	//    dividerColor and raycastTarget=false in the lifted IL.
	//  - Divider loop: lifted loop runs count times (i = 0..count-1) when count>1,
	//    alternating the rotation sign.
	//  - SetTime: the lifted loop stores stageEnds[++i] into prev before the loop
	//    test (would read out of bounds on the last iteration); reconstructed as
	//    reading stageEnds[i] into end before the increment. Threshold 0.0001f and
	//    clamp to [0,1] are exact lifted constants.
	//  - dividerWidth is only assigned 3f in the constructor and never read by the
	//    recovered IL; kept as the serialized field with its lifted default.
	//  - The constructor stores default(Color) into the three colour fields; kept
	//    as explicit default(Color) assignments. Colour initializers were likely
	//    non-zero in the original editor data (IL-loss), so serialized scene values
	//    are expected to override them.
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

		public void Build(int count)
		{
			if (cellArea == null)
			{
				return;
			}
			for (int i = cellArea.childCount - 1; i >= 0; i--)
			{
				Transform child = cellArea.GetChild(i);
				if (child == null)
				{
					continue;
				}
				if (Application.isPlaying)
				{
					Object.Destroy(child.gameObject);
				}
				else
				{
					Object.DestroyImmediate(child.gameObject);
				}
			}
			fills.Clear();
			if (count > 0)
			{
				for (int j = 0; j < count; j++)
				{
					GameObject cell = new GameObject("Cell" + j, typeof(RectTransform), typeof(Image));
					RectTransform rt = cell.transform as RectTransform;
					rt.SetParent(cellArea, false);
					rt.anchorMin = Vector2.zero;
					rt.anchorMax = Vector2.zero;
					rt.offsetMax = Vector2.zero;
					rt.offsetMin = Vector2.zero;
					Image image = cell.GetComponent<Image>();
					image.sprite = fillSprite;
					image.type = Image.Type.Filled;
					image.fillMethod = Image.FillMethod.Horizontal;
					image.fillOrigin = 0;
					image.fillAmount = 0f;
					image.raycastTarget = false;
					Color color;
					if (count <= 1)
					{
						color = firstCellColor;
					}
					else
					{
						float t = Mathf.Clamp01((float)j / (float)(count - 1));
						color = Color.Lerp(firstCellColor, lastCellColor, t);
					}
					image.color = color;
					fills.Add(image);
				}
			}
			if (count > 1)
			{
				for (int k = 0; k < count; k++)
				{
					GameObject divider = new GameObject("Divider" + k, typeof(RectTransform), typeof(Image));
					RectTransform rt = divider.transform as RectTransform;
					rt.SetParent(cellArea, false);
					rt.anchorMin = Vector2.zero;
					rt.anchorMax = Vector2.zero;
					rt.sizeDelta = Vector2.zero;
					rt.anchoredPosition = Vector2.zero;
					float angle = ((k % 2) != 0) ? -1.5f : 1.5f;
					rt.localRotation = Quaternion.Euler(0f, 0f, angle);
					Image image = divider.GetComponent<Image>();
					image.color = dividerColor;
					image.raycastTarget = false;
				}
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
			float prev = 0f;
			for (int i = 0; i < fills.Count; i++)
			{
				float end = stageEnds[i];
				float span = end - prev;
				if (span < 0.0001f)
				{
					span = 0.0001f;
				}
				float amount = (elapsed - prev) / span;
				if (amount < 0f)
				{
					amount = 0f;
				}
				else if (amount > 1f)
				{
					amount = 1f;
				}
				fills[i].fillAmount = amount;
				prev = end;
			}
		}

		public TimerGauge()
		{
			firstCellColor = default(Color);
			lastCellColor = default(Color);
			dividerColor = default(Color);
			dividerWidth = 3f;
			fills = new List<Image>();
		}
	}
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

// tam23 helper override (agent-53), carrying the agent-15 tam13 reconstruction (branch
// agent-15/help-tam13) and re-audited line-by-line against the recovered ILSpy 11 decompile
// and the raw Cpp2IL-lifted IL below. Original header: tam13 helper override (agent-15),
// reconstructed from the recovered Assembly-CSharp.dll
// (SHA-256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9, Cpp2IL-lifted IL):
//   PainFlash::Flash (RVA 0x828b4), Play (0x82a74), Run (0x82b88), SetAlpha (0x82bcc),
//   Create (0x82be8), EdgeSprite (0x83424), Edge (0x836e8), OnDestroy (0x837bc), .ctor (0x83808),
//   <Run>d__12::MoveNext (0x1d0e18).
// IL evidence:
//   Play/Flash: thickness clamp (>1f ? thickness : 1f), Image.pixelsPerUnitMultiplier = 64f / num,
//     StopCoroutine(_run) when non-null, StartCoroutine(Run()).
//   Run: t=0; while (t < inTime) { t += Time.unscaledDeltaTime; SetAlpha(t/inTime*peakAlpha); yield null; }
//     t=0; while (t < outTime) { t += Time.unscaledDeltaTime; u=1-t/outTime; SetAlpha(u*u*peakAlpha); yield null; }
//     SetAlpha(0); _run=null. The nested <Run>d__12 state machine class is kept because the
//     recovered PartCondition.cs still references PainFlash.<Run>d__12 directly, and both the
//     nested type and its _003C_003E1__state field are public (IL: private) so the untouched
//     PartCondition.cs object initializer still compiles.
//   Create: scan FindObjectsByType<RectTransform>(Include, None) for "MaskArea" under "Body" with valid
//     scene; warn "[PainFlash] Canvas/Body/MaskArea not found" when absent; build sibling "PainFlash"
//     with RectTransform+Image copying layer/anchorMin/anchorMax/pivot/anchoredPosition/sizeDelta and
//     sibling index +1; raycastTarget=false; sprite=EdgeSprite(); type=Sliced; fillCenter=true;
//     _image=image; SetAlpha(0f).
//   EdgeSprite: 130x130 RGBA32 texture "PainFlashEdge" (Clamp, Bilinear), 16900 Color32 pixels;
//     alpha = 255 * (1 - (1-Edge(x))*(1-Edge(y))); Sprite.Create(100f, 0u, FullRect, border).
//   Edge(distance): t = Clamp01(1 - (distance+0.5f) * (1f/64f)); return t*t*t.
// HYPOTHESIS (lost in Cpp2IL IL recovery, marked in comments below):
//   - tint default (ctor note "Unmanaged memory load: [181F45AC0]", IL shows only zero store):
//     initialized to Color.white; a zero/transparent tint would make the flash invisible.
//   - SetAlpha Color construction (IL only shows ldfld _image + call Graphic::set_color with lost
//     struct init): new Color(tint.r, tint.g, tint.b, a).
//   - Flash delegates to Play(): recovered IL has Play's body inlined into Flash with s_instance
//     field loads lost as "Unmanaged memory load ... Behaviour+40/+48" (Image at +0x40, Coroutine at
//     +0x48); PartCondition.cs contains the same inlined sequence. The inlined Flash IL ends with a
//     non-empty-stack warning and pops the StartCoroutine result without a stfld _run (stack-lift
//     artifact), so delegating to Play() restores the shared intended logic.
//   - EdgeSprite pixel Color32 ctor (lost Cpp2IL unresolved-method note at RVA 0x1803EDE40): white RGB
//     with the computed alpha. Sprite rect/pivot/border defaults: Rect(0,0,130,130), pivot (0.5,0.5),
//     border Vector4(64,64,64,64) = EdgePx on all four sides (matches 64f/thickness scaling and
//     130 = 64+2+64). FullRect is default(SpriteMeshType) already present in IL.
//   - <Run>d__12::MoveNext null guard: IL uses ceq against null (not UnityEngine.Object
//     op_Equality), restored as (object)painFlash == null; the lifted null path allocates a
//     NullReferenceException and returns a cast artifact, restored as returning false.
//   - <Run>d__12::.ctor: raw IL calls the empty IDisposable.Dispose() before storing the state;
//     omitted as a Cpp2IL lifting artifact with no observable effect.
public class PainFlash : MonoBehaviour
{
	[CompilerGenerated]
	public sealed class _003CRun_003Ed__12 : IEnumerator<object>, IEnumerator, IDisposable
	{
		// Public (IL: private) for untouched PartCondition.cs, which constructs this type
		// and sets _003C_003E1__state in its object initializer.
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public PainFlash _003C_003E4__this;

		private float _003Ct_003E5__2;

		object IEnumerator<object>.Current
		{
			[DebuggerHidden]
			get
			{
				return _003C_003E2__current;
			}
		}

		object IEnumerator.Current
		{
			[DebuggerHidden]
			get
			{
				return _003C_003E2__current;
			}
		}

		[DebuggerHidden]
		public _003CRun_003Ed__12(int _003C_003E1__state)
		{
			// HYPOTHESIS: raw IL inserts a call to the empty IDisposable.Dispose() before
			// storing the state; treated as a Cpp2IL lifting artifact with no effect.
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			PainFlash painFlash = _003C_003E4__this;
			int num = _003C_003E1__state;
			if (num == 0)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 = 0f;
			}
			else if (num == 1)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 += Time.unscaledDeltaTime;
			}
			else if (num == 2)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 += Time.unscaledDeltaTime;
				goto IL_00b9;
			}
			else
			{
				return false;
			}
			// HYPOTHESIS: IL null guard is a reference ceq against null; its lifted null path
			// allocates NullReferenceException and returns a cast artifact, restored as false.
			if ((object)painFlash == null)
			{
				return false;
			}
			if (painFlash.inTime > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / painFlash.inTime;
				painFlash.SetAlpha(num2 * painFlash.peakAlpha);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			_003Ct_003E5__2 = 0f;
			IL_00b9:
			if (painFlash.outTime > _003Ct_003E5__2)
			{
				float num3 = _003Ct_003E5__2 / painFlash.outTime;
				float num4 = 1f - num3;
				painFlash.SetAlpha(num4 * num4 * painFlash.peakAlpha);
				_003C_003E2__current = null;
				_003C_003E1__state = 2;
				return true;
			}
			painFlash.SetAlpha(0f);
			painFlash._run = null;
			return false;
		}

		bool IEnumerator.MoveNext()
		{
			return MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
		}
	}

	[Tooltip("Glow width from the frame edge inwards (canvas pixels)")]
	public float thickness = 120f;

	[Range(0f, 1f)]
	public float peakAlpha = 0.85f;

	// HYPOTHESIS: lost default value in .ctor; white so the edge glow is visible.
	public Color tint = Color.white;

	[Tooltip("Seconds to light up / to fade away")]
	public float inTime = 0.08f;

	public float outTime = 0.55f;

	private const int EdgePx = 64;

	public static PainFlash s_instance;

	private static Sprite s_edgeSprite;

	private Image _image;

	private Coroutine _run;

	public static void Flash()
	{
		if (s_instance == null)
		{
			s_instance = Create();
		}
		if (s_instance != null)
		{
			// HYPOTHESIS: IL shows Play's body inlined here against s_instance (see header).
			s_instance.Play();
		}
	}

	private void Play()
	{
		if (isActiveAndEnabled)
		{
			float num = ((thickness > 1f) ? thickness : 1f);
			_image.pixelsPerUnitMultiplier = 64f / num;
			if (_run != null)
			{
				StopCoroutine(_run);
			}
			_run = StartCoroutine(Run());
		}
	}

	private IEnumerator Run()
	{
		return new _003CRun_003Ed__12(0)
		{
			_003C_003E4__this = this
		};
	}

	private void SetAlpha(float a)
	{
		// HYPOTHESIS: lost Color struct construction in IL; tint RGB with animated alpha.
		_image.color = new Color(tint.r, tint.g, tint.b, a);
	}

	public static PainFlash Create()
	{
		RectTransform rectTransform = null;
		RectTransform[] array = UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
		if (array != null)
		{
			for (int i = 0; i < array.Length; i++)
			{
				RectTransform rectTransform2 = array[i];
				if (!(rectTransform2 != null) || !(rectTransform2.name == "MaskArea") || !(rectTransform2.parent != null) || !(rectTransform2.parent.name == "Body") || !rectTransform2.gameObject.scene.IsValid())
				{
					continue;
				}
				rectTransform = rectTransform2;
				break;
			}
		}
		if (rectTransform == null)
		{
			Debug.LogWarning("[PainFlash] Canvas/Body/MaskArea not found");
			return null;
		}
		GameObject gameObject = new GameObject("PainFlash", typeof(RectTransform), typeof(Image));
		gameObject.layer = rectTransform.gameObject.layer;
		RectTransform component = gameObject.GetComponent<RectTransform>();
		component.SetParent(rectTransform.parent, false);
		component.anchorMin = rectTransform.anchorMin;
		component.anchorMax = rectTransform.anchorMax;
		component.pivot = rectTransform.pivot;
		component.anchoredPosition = rectTransform.anchoredPosition;
		component.sizeDelta = rectTransform.sizeDelta;
		component.SetSiblingIndex(rectTransform.GetSiblingIndex() + 1);
		Image component2 = gameObject.GetComponent<Image>();
		component2.raycastTarget = false;
		component2.sprite = EdgeSprite();
		component2.type = Image.Type.Sliced;
		component2.fillCenter = true;
		PainFlash painFlash = gameObject.AddComponent<PainFlash>();
		painFlash._image = component2;
		painFlash.SetAlpha(0f);
		return painFlash;
	}

	private static Sprite EdgeSprite()
	{
		if (s_edgeSprite == null)
		{
			Texture2D texture2D = new Texture2D(130, 130, TextureFormat.RGBA32, false);
			texture2D.wrapMode = TextureWrapMode.Clamp;
			texture2D.filterMode = FilterMode.Bilinear;
			texture2D.name = "PainFlashEdge";
			Color32[] array = new Color32[16900];
			for (int i = 0; i < 130; i++)
			{
				int num = 129 - i;
				int distance = ((i < num) ? i : num);
				float num2 = Edge(distance);
				float num3 = 1f - num2;
				for (int j = 0; j < 130; j++)
				{
					int num4 = 129 - j;
					int distance2 = ((j < num4) ? j : num4);
					float num5 = Edge(distance2);
					float num6 = 1f - num5;
					float num7 = num6 * num3;
					float num8 = 1f - num7;
					float num9 = num8 * 255f;
					// HYPOTHESIS: lost Color32 ctor at RVA 0x1803EDE40; white RGB with edge alpha.
					array[i * 130 + j] = new Color32(255, 255, 255, (byte)num9);
				}
			}
			texture2D.SetPixels32(array);
			texture2D.Apply();
			// HYPOTHESIS: rect/pivot/border struct defaults were lost in IL; 130x130 rect,
			// centered pivot, 64px 9-slice border matching EdgePx and 64f/thickness scaling.
			s_edgeSprite = Sprite.Create(texture2D, new Rect(0f, 0f, 130f, 130f), new Vector2(0.5f, 0.5f), 100f, 0u, SpriteMeshType.FullRect, new Vector4(64f, 64f, 64f, 64f));
			return s_edgeSprite;
		}
		return s_edgeSprite;
	}

	private static float Edge(int distance)
	{
		float num = (float)distance + 0.5f;
		float num2 = num * (1f / 64f);
		float num3 = 1f - num2;
		if (num3 < 0f)
		{
			num3 = 0f;
		}
		else if (num3 > 1f)
		{
			num3 = 1f;
		}
		float num4 = num3 * num3;
		return num4 * num3;
	}

	private void OnDestroy()
	{
		if (s_instance == this)
		{
			s_instance = null;
		}
	}

	public PainFlash()
	{
		thickness = 120f;
		peakAlpha = 0.85f;
		// HYPOTHESIS: lost default value in .ctor (see header).
		tint = Color.white;
		inTime = 0.08f;
		outTime = 0.55f;
	}
}

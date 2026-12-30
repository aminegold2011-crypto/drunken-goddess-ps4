using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

public class PainFlash : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CRun_003Ed__12 : IEnumerator<object>, IEnumerator, IDisposable
	{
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
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			//IL_0105: Expected I4, but got I8
			//IL_0039: Expected Obj, but got I4
			//IL_024f: Expected I4, but got Obj
			//IL_00cd: Expected I4, but got I8
			//IL_0076: Expected I4, but got I8
			PainFlash painFlash = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					if ((nint)obj != 1)
					{
						goto IL_0233;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__2;
					_003Ct_003E5__2 = num;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0241;
					}
					goto IL_024f;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime2 = Time.unscaledDeltaTime;
				float num2 = unscaledDeltaTime2 + _003Ct_003E5__2;
				_003Ct_003E5__2 = num2;
			}
			else
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 = 0f;
			}
			if ((object)_003C_003E4__this == null)
			{
				goto IL_0241;
			}
			if (painFlash.inTime > _003Ct_003E5__2)
			{
				float num3 = _003Ct_003E5__2 / painFlash.inTime;
				float alpha = num3 * painFlash.peakAlpha;
				_003C_003E4__this.SetAlpha(alpha);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				goto IL_0294;
			}
			_003Ct_003E5__2 = 0f;
			goto IL_024f;
			IL_0294:
			return true;
			IL_0233:
			return false;
			IL_0241:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_024f:
			if (painFlash.outTime > _003Ct_003E5__2)
			{
				float num4 = _003Ct_003E5__2 / painFlash.outTime;
				float num5 = 1f - num4;
				float num6 = num5 * painFlash.peakAlpha;
				float alpha2 = num6 * num5;
				_003C_003E4__this.SetAlpha(alpha2);
				_003C_003E2__current = null;
				_003C_003E1__state = 2;
				goto IL_0294;
			}
			_003C_003E4__this.SetAlpha(0f);
			painFlash._run = null;
			goto IL_0233;
		}

		bool IEnumerator.MoveNext()
		{
			//ILSpy generated this explicit interface implementation from .override directive in MoveNext
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			NotSupportedException ex = new NotSupportedException();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
			throw ex;
		}
	}

	[Tooltip("Glow width from the frame edge inwards (canvas pixels)")]
	public float thickness;

	[Range(0f, 1f)]
	public float peakAlpha;

	public Color tint;

	[Tooltip("Seconds to light up / to fade away")]
	public float inTime;

	public float outTime;

	private const int EdgePx = 64;

	private static PainFlash s_instance;

	private static Sprite s_edgeSprite;

	private Image _image;

	private Coroutine _run;

	public static void Flash()
	{
		//IL_00b7: Invalid comparison between F4 and I
		//IL_0154: Expected Obj, but got I
		//IL_00e7: Expected F4, but got I
		//IL_0102: Expected Obj, but got I
		if (s_instance == null)
		{
			PainFlash painFlash = Create();
			s_instance = painFlash;
		}
		if (!(s_instance != null))
		{
			return;
		}
		Behaviour behaviour = s_instance;
		if (s_instance.isActiveAndEnabled)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rdi_v2 (UnityEngine.Behaviour)+20]");
			bool flag = !(1f < 0f);
			float num = 1f;
			if (!flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rdi_v2 (UnityEngine.Behaviour)+20]");
				num = 0f;
			}
			float pixelsPerUnitMultiplier = 64f / num;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rdi_v2 (UnityEngine.Behaviour)+40]");
			((Image)0).pixelsPerUnitMultiplier = pixelsPerUnitMultiplier;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rdi_v2 (UnityEngine.Behaviour)+48]");
			if ((nint)0 != 0)
			{
				PainFlash painFlash2 = s_instance;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v105 @ rdi_v2 (UnityEngine.Behaviour)+48]");
				painFlash2.StopCoroutine((Coroutine)0);
			}
			_003CRun_003Ed__12 obj = new _003CRun_003Ed__12(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = s_instance;
			Coroutine coroutine = s_instance.StartCoroutine(obj);
		}
	}

	private void Play()
	{
		if (isActiveAndEnabled)
		{
			bool flag = !(1f < thickness);
			float num = 1f;
			if (!flag)
			{
				num = thickness;
			}
			float pixelsPerUnitMultiplier = 64f / num;
			_image.pixelsPerUnitMultiplier = pixelsPerUnitMultiplier;
			if (_run != null)
			{
				StopCoroutine(_run);
			}
			_003CRun_003Ed__12 obj = new _003CRun_003Ed__12(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine run = StartCoroutine(obj);
			_run = run;
		}
	}

	[IteratorStateMachine(typeof(_003CRun_003Ed__12))]
	private IEnumerator Run()
	{
		_003CRun_003Ed__12 obj = new _003CRun_003Ed__12(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	private unsafe void SetAlpha(float a)
	{
		//IL_000f: Expected VT, but got Ref
		object obj = default;
		_image.color = (Color)(&obj);
	}

	private static PainFlash Create()
	{
		//IL_0030: Expected VT, but got I4
		//IL_0826: Expected I4, but got Obj
		//IL_02dd: Expected VT, but got Obj
		//IL_0113: Expected I4, but got Obj
		//IL_032d: Expected I, but got Obj
		//IL_0342: Expected I4, but got Obj
		//IL_0277: Unknown result type (might be due to invalid IL or missing references)
		//IL_027c: Expected Obj, but got Unknown
		//IL_03a6: Expected VT, but got Obj
		//IL_075c: Expected I4, but got Obj
		//IL_03d4: Expected I, but got Obj
		//IL_03f9: Expected I4, but got Obj
		//IL_0414: Expected I4, but got Obj
		//IL_0486: Expected I4, but got Obj
		//IL_01e3: Expected I4, but got Obj
		//IL_07fd: Expected I4, but got Obj
		RectTransform[] array = UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
		bool flag = array == null;
		Scene scene = (Scene)0;
		Transform transform = null;
		FindObjectsSortMode findObjectsSortMode = FindObjectsSortMode.None;
		Transform transform2 = null;
		FindObjectsSortMode sortMode = FindObjectsSortMode.None;
		PainFlash painFlash;
		NullReferenceException ex;
		if (!flag)
		{
			UnityEngine.Object obj;
			while (true)
			{
				bool flag2 = (nint)transform2 >= array.Length;
				obj = null;
				if (flag2)
				{
					break;
				}
				if ((nint)transform < array.Length)
				{
					bool flag3 = (object)array[(object)transform] == null;
					sortMode = findObjectsSortMode;
					if (!flag3)
					{
						string text = array[(object)transform].name;
						bool flag4 = text == "MaskArea";
						bool flag5 = !flag4;
						findObjectsSortMode = (FindObjectsSortMode)"MaskArea";
						if (flag5)
						{
							goto IL_026e;
						}
						Transform parent = array[(object)transform].parent;
						bool flag6 = parent != null;
						bool flag7 = !flag6;
						findObjectsSortMode = FindObjectsSortMode.None;
						if (flag7)
						{
							goto IL_026e;
						}
						Transform parent2 = array[(object)transform].parent;
						bool flag8 = (object)parent2 == null;
						sortMode = FindObjectsSortMode.None;
						if (!flag8)
						{
							string text2 = parent2.name;
							bool flag9 = text2 == "Body";
							bool flag10 = !flag9;
							findObjectsSortMode = (FindObjectsSortMode)"Body";
							if (flag10)
							{
								goto IL_026e;
							}
							GameObject gameObject = array[(object)transform].gameObject;
							bool flag11 = (object)gameObject == null;
							sortMode = FindObjectsSortMode.None;
							if (!flag11)
							{
								Scene scene2 = gameObject.scene;
								bool flag12 = scene.IsValid();
								scene = scene2;
								findObjectsSortMode = FindObjectsSortMode.None;
								if (!flag12)
								{
									goto IL_026e;
								}
								obj = array[(object)transform];
								break;
							}
						}
					}
					goto IL_0781;
				}
				goto IL_079a;
				IL_026e:
				transform = (Transform)(transform + 1);
				transform2 = transform;
			}
			if (!(obj != null))
			{
				Debug.LogWarning("[PainFlash] Canvas/Body/MaskArea not found");
				painFlash = null;
				goto IL_0814;
			}
			Type[] array2 = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag13 = array2 == null;
			sortMode = FindObjectsSortMode.None;
			if (!flag13)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v647 @ rdx_v50 (Il2CppClass<System.Type[]>)+40]");
					RectTransform[] array3 = UnityEngine.Object.FindObjectsByType<RectTransform>((FindObjectsInactive)typeFromHandle, FindObjectsSortMode.None);
					if (array3 == null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v647 @ rdx_v50 (Il2CppClass<System.Type[]>)+40]");
						RectTransform[] array4 = UnityEngine.Object.FindObjectsByType<RectTransform>((FindObjectsInactive)typeFromHandle, FindObjectsSortMode.None);
						throw array4;
					}
				}
				if (array2.Length > 0)
				{
					array2[0] = typeFromHandle;
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
					if ((object)typeFromHandle2 != null)
					{
						nint num2 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v695 @ rdx_v48 (Il2CppClass<System.Type[]>)+40]");
						FindObjectsSortMode sortMode2 = FindObjectsSortMode.None;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v695 @ rdx_v48 (Il2CppClass<System.Type[]>)+40]");
						RectTransform[] array5 = UnityEngine.Object.FindObjectsByType<RectTransform>((FindObjectsInactive)typeFromHandle2, FindObjectsSortMode.None);
						bool flag14 = array5 == null;
						FindObjectsInactive findObjectsInactive = (FindObjectsInactive)typeFromHandle2;
						if (flag14)
						{
							RectTransform[] array6 = UnityEngine.Object.FindObjectsByType<RectTransform>(findObjectsInactive, sortMode2);
							throw array6;
						}
					}
					if (array2.Length > 1)
					{
						array2[1] = typeFromHandle2;
						GameObject gameObject2 = new GameObject("PainFlash", array2);
						bool flag15 = (object)obj == null;
						sortMode = (FindObjectsSortMode)"PainFlash";
						if (!flag15)
						{
							GameObject gameObject3 = ((Component)obj).gameObject;
							bool flag16 = (object)gameObject3 == null;
							sortMode = FindObjectsSortMode.None;
							if (!flag16)
							{
								int layer = gameObject3.layer;
								bool flag17 = (object)gameObject2 == null;
								sortMode = FindObjectsSortMode.None;
								if (!flag17)
								{
									gameObject2.layer = layer;
									Transform transform3 = gameObject2.transform;
									if ((object)transform3 != null)
									{
										bool flag18 = (object)transform3.GetType() != typeof(RectTransform);
										Transform transform4 = null;
										if (!flag18)
										{
											transform4 = transform3;
										}
										bool flag19 = (object)transform4 == null;
										sortMode = (FindObjectsSortMode)typeof(RectTransform);
										ex = (NullReferenceException)(object)transform3;
										if (flag19)
										{
											goto IL_0819;
										}
										Transform parent3 = ((Transform)obj).parent;
										transform4.SetParent(parent3, worldPositionStays: false);
										Vector2 anchorMin = ((RectTransform)obj).anchorMin;
										((RectTransform)transform4).anchorMin = anchorMin;
										Vector2 anchorMax = ((RectTransform)obj).anchorMax;
										((RectTransform)transform4).anchorMax = anchorMax;
										Vector2 pivot = ((RectTransform)obj).pivot;
										((RectTransform)transform4).pivot = pivot;
										Vector2 anchoredPosition = ((RectTransform)obj).anchoredPosition;
										((RectTransform)transform4).anchoredPosition = anchoredPosition;
										Vector2 sizeDelta = ((RectTransform)obj).sizeDelta;
										((RectTransform)transform4).sizeDelta = sizeDelta;
										int siblingIndex = ((Transform)obj).GetSiblingIndex();
										int siblingIndex2 = siblingIndex + 1;
										transform4.SetSiblingIndex(siblingIndex2);
										Image component = gameObject2.GetComponent<Image>();
										bool flag20 = (object)component == null;
										sortMode = FindObjectsSortMode.None;
										if (!flag20)
										{
											component.raycastTarget = false;
											Sprite sprite = EdgeSprite();
											component.sprite = sprite;
											component.type = Image.Type.Sliced;
											component.fillCenter = true;
											painFlash = gameObject2.AddComponent<PainFlash>();
											bool flag21 = (object)painFlash == null;
											sortMode = FindObjectsSortMode.None;
											if (!flag21)
											{
												painFlash._image = component;
												painFlash.SetAlpha(0f);
												goto IL_0814;
											}
										}
									}
									else
									{
										Transform parent4 = ((Transform)obj).parent;
										sortMode = FindObjectsSortMode.None;
									}
								}
							}
						}
						goto IL_0781;
					}
				}
				goto IL_079a;
			}
		}
		goto IL_0781;
		IL_079a:
		return (PainFlash)(object)new IndexOutOfRangeException();
		IL_0781:
		ex = new NullReferenceException();
		goto IL_0819;
		IL_0814:
		return painFlash;
		IL_0819:
		RectTransform[] array7 = UnityEngine.Object.FindObjectsByType<RectTransform>((FindObjectsInactive)ex, sortMode);
		goto IL_079a;
	}

	private unsafe static Sprite EdgeSprite()
	{
		//IL_00d9: Expected Obj, but got I4
		//IL_00e1: Unknown result type (might be due to invalid IL or missing references)
		//IL_00e6: Expected Obj, but got Unknown
		//IL_0184: Expected VT, but got Ref
		if (s_edgeSprite == null)
		{
			bool flag = default;
			Texture2D texture2D = new Texture2D(130, 130, TextureFormat.RGBA32, flag);
			if ((object)texture2D != null)
			{
				texture2D.wrapMode = TextureWrapMode.Clamp;
				texture2D.filterMode = FilterMode.Bilinear;
				texture2D.name = "PainFlashEdge";
				Color32[] array = new Color32[16900];
				int num = 0;
				object obj3 = default;
				Vector2 pivot = default;
				SpriteMeshType meshType = default;
				Vector4 border = default;
				while (true)
				{
					int num2 = 129 - num;
					bool flag2 = num < num2;
					int distance = num;
					if (!flag2)
					{
						distance = num2;
					}
					float num3 = Edge(distance);
					float num4 = 1f - num3;
					int num5 = 0;
					while (true)
					{
						int num6 = 129 - num5;
						bool flag3 = num5 < num6;
						int distance2 = num5;
						if (!flag3)
						{
							distance2 = num6;
						}
						float num7 = Edge(distance2);
						float num8 = 1f - num7;
						float num9 = num8 * num4;
						float num10 = 1f - num9;
						float num11 = num10 * 255f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
						if (array == null)
						{
							break;
						}
						object obj = num * 130;
						object obj2 = obj + num5;
						num5++;
						_ = 65535;
						if (num5 < 130)
						{
							continue;
						}
						goto IL_011c;
					}
					break;
					IL_011c:
					num++;
					if (num >= 130)
					{
						texture2D.SetPixels32(array);
						texture2D.Apply();
						Sprite sprite = Sprite.Create(texture2D, (Rect)(&obj3), pivot, 100f, flag ? 1u : 0u, meshType, border);
						s_edgeSprite = sprite;
						return s_edgeSprite;
					}
				}
			}
			return (Sprite)(object)new NullReferenceException();
		}
		return s_edgeSprite;
	}

	private static float Edge(int distance)
	{
		//IL_009d: Expected F4, but got I4
		float num = (float)distance + 0.5f;
		float num2 = num * (1f / 64f);
		float num3 = 1f - num2;
		if (!(0f > num3))
		{
			if (num3 > 1f)
			{
				float num4 = 1f * 1f;
				return num4 * 1f;
			}
		}
		else
		{
			num3 = 0f;
		}
		float num5 = num3 * num3;
		return num5 * num3;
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
		//IL_0012: Expected VT, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45AC0]");
		tint = (Color)0;
		thickness = 120f;
		peakAlpha = 0.85f;
		inTime = 0.08f;
		outTime = 0.55f;
	}
}

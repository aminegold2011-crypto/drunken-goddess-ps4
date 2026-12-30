using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

public class MTimingBar : MonoBehaviour
{
	public struct Zone
	{
		public float start;

		public float end;

		public Color color;

		public string labelKey;
	}

	[CompilerGenerated]
	private sealed class _003CRun_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MTimingBar _003C_003E4__this;

		public string titleKey;

		public List<Zone> zones;

		public float speed;

		public float speedVariance;

		private float _003Cwidth_003E5__2;

		private float _003Cinset_003E5__3;

		private float _003Csweep_003E5__4;

		private bool _003Cforward_003E5__5;

		private float _003CsweepSpeed_003E5__6;

		private Image _003Chit_003E5__7;

		private Color _003CbaseColor_003E5__8;

		private float _003Cf_003E5__9;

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
		public _003CRun_003Ed__17(int _003C_003E1__state)
		{
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private unsafe bool MoveNext()
		{
			//IL_0695: Expected I4, but got I8
			//IL_0787: Expected I4, but got Obj
			//IL_0015: Expected Obj, but got I4
			//IL_00f2: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_00d6: Expected I4, but got I8
			//IL_00de: Expected Obj, but got I
			//IL_0048: Unknown result type (might be due to invalid IL or missing references)
			//IL_004d: Expected Obj, but got Unknown
			//IL_009e: Expected I4, but got I8
			//IL_02a4: Expected F4, but got I4
			//IL_008a: Expected I4, but got I8
			//IL_0622: Expected VT, but got Ref
			//IL_0634: Expected VT, but got I4
			//IL_05dd: Expected VT, but got Ref
			//IL_0360: Expected I4, but got I8
			//IL_03eb: Invalid comparison between F4 and Obj
			//IL_0902: Unknown result type (might be due to invalid IL or missing references)
			//IL_0907: Expected Obj, but got Unknown
			//IL_0430: Invalid comparison between VT and F4
			//IL_0574: Expected VT, but got F4
			//IL_0451: Expected I4, but got Obj
			MTimingBar mTimingBar = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			RectTransform rectTransform;
			int index = default;
			if (!flag)
			{
				object obj = _003C_003E1__state - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						object obj3 = obj2 - 1;
						if (!flag)
						{
							if ((nint)obj3 != 1)
							{
								goto IL_0678;
							}
							_003C_003E1__state = -1;
							goto IL_07b0;
						}
						_003C_003E1__state = -1;
						float deltaTime = Time.deltaTime;
						float num = deltaTime + _003Cf_003E5__9;
						_003Cf_003E5__9 = num;
						goto IL_07cf;
					}
					_003C_003E1__state = -1;
					IntPtr intPtr = default;
					rectTransform = (RectTransform)(nint)intPtr;
					goto IL_07f1;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					rectTransform = mTimingBar.zoneRoot;
					if ((object)mTimingBar.zoneRoot != null)
					{
						Rect rect = mTimingBar.zoneRoot.rect;
						float maxInclusive = speedVariance + 1f;
						_003Cwidth_003E5__2 = rect.width;
						float minInclusive = 1f - speedVariance;
						_003Cinset_003E5__3 = 4f;
						_003Cforward_003E5__5 = true;
						float num2 = UnityEngine.Random.Range(minInclusive, maxInclusive);
						float num3 = num2 * speed;
						_003CsweepSpeed_003E5__6 = num3;
						index = 0;
						goto IL_07f1;
					}
				}
			}
			else
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					mTimingBar.titleKey = titleKey;
					_003C_003E4__this.SetZones(zones);
					_003C_003E4__this.ApplyTexts();
					GameObject gameObject = _003C_003E4__this.gameObject;
					if ((object)gameObject != null)
					{
						gameObject.SetActive(value: true);
						Transform transform = _003C_003E4__this.transform;
						if ((object)transform != null)
						{
							transform.SetAsLastSibling();
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							goto IL_0926;
						}
					}
				}
			}
			goto IL_0779;
			IL_0779:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_07cf:
			object obj4 = default;
			if (0.45f > _003Cf_003E5__9)
			{
				float num4 = _003Cf_003E5__9 / 0.45f;
				if (0f > num4 || num4 > 1f)
				{
				}
				if ((object)_003Chit_003E5__7 != null)
				{
					_003Chit_003E5__7.color = (Color)(&obj4);
					_003C_003E2__current = null;
					_003C_003E1__state = 3;
					goto IL_0926;
				}
			}
			else if ((object)_003Chit_003E5__7 != null)
			{
				_003Chit_003E5__7.color = (Color)(&obj4);
				_003Chit_003E5__7 = null;
				_003CbaseColor_003E5__8 = (Color)0;
				goto IL_07b0;
			}
			goto IL_0779;
			IL_07f1:
			float deltaTime2 = Time.deltaTime;
			float num5 = deltaTime2 * _003CsweepSpeed_003E5__6;
			float num6 = (_003Csweep_003E5__4 = num5 + _003Csweep_003E5__4);
			if (!(num6 < 1f))
			{
				bool flag2 = !_003Cforward_003E5__5;
				float num7 = num6 - 1f;
				float maxInclusive2 = speedVariance + 1f;
				_003Cforward_003E5__5 = flag2;
				_003Csweep_003E5__4 = num7;
				float minInclusive2 = 1f - speedVariance;
				float num8 = UnityEngine.Random.Range(minInclusive2, maxInclusive2);
				float num9 = num8 * speed;
				_003CsweepSpeed_003E5__6 = num9;
				index = 0;
			}
			float num10 = _003Csweep_003E5__4;
			if (!(0f > _003Csweep_003E5__4))
			{
				if (num10 > 1f)
				{
					num10 = 1f;
				}
			}
			else
			{
				num10 = 0f;
			}
			float num11 = num10 * (float)Math.PI;
			Zone zone = ((List<Zone>)(object)rectTransform)[index];
			float num12 = num11 * 0.5f;
			float num13 = 0.5f - num12;
			if (!_003Cforward_003E5__5)
			{
				float num14 = 1f - num13;
				num13 = num14;
			}
			if ((object)_003C_003E4__this != null && (object)mTimingBar.needle != null)
			{
				Vector2 anchoredPosition = default;
				mTimingBar.needle.anchoredPosition = anchoredPosition;
				if (!Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space))
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					goto IL_0926;
				}
				mTimingBar.Result = -1;
				List<Zone> list = zones;
				bool flag3 = zones == null;
				Image image = null;
				Image image2 = null;
				if (!flag3)
				{
					Vector2 vector = default;
					while (true)
					{
						Image image3 = image2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v185 @ rax_v22 (System.Collections.Generic.List`1<MTimingBar+Zone>)+18]");
						if ((nint)image3 >= 0)
						{
							break;
						}
						if (zones != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181038960");
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num13) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4))
							{
								if (zones == null)
								{
									goto IL_0779;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181038960");
								if (vector >= (object)num13)
								{
									mTimingBar.Result = (int)image;
								}
							}
							list = zones;
							image = (Image)(image + 1);
							if (zones != null)
							{
								image2 = image;
								continue;
							}
						}
						goto IL_0779;
					}
					if (mTimingBar.Result < 0)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(0.3f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 4;
						goto IL_0926;
					}
					if (mTimingBar.zoneObjects != null)
					{
						GameObject gameObject2 = mTimingBar.zoneObjects[mTimingBar.Result];
						if ((object)gameObject2 != null)
						{
							Image component = gameObject2.GetComponent<Image>();
							_003Chit_003E5__7 = component;
							if ((object)_003Chit_003E5__7 != null)
							{
								Color color = _003Chit_003E5__7.color;
								_003Cf_003E5__9 = 0f;
								_003CbaseColor_003E5__8 = (Color)color.r;
								goto IL_07cf;
							}
						}
					}
				}
			}
			goto IL_0779;
			IL_0926:
			return true;
			IL_07b0:
			if ((object)_003C_003E4__this != null)
			{
				GameObject gameObject3 = _003C_003E4__this.gameObject;
				if ((object)gameObject3 != null)
				{
					gameObject3.SetActive(value: false);
					goto IL_0678;
				}
			}
			goto IL_0779;
			IL_0678:
			return false;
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

	private RectTransform bar;

	private RectTransform zoneRoot;

	private RectTransform needle;

	private Text title;

	private string titleKey;

	private readonly List<(Text text, string key)> zoneLabels;

	private readonly List<GameObject> zoneObjects;

	public int Result { get; private set; }

	private void Awake()
	{
		Action value = ApplyTexts;
		LanguageManager.OnLanguageChanged += value;
	}

	private void OnDestroy()
	{
		Action value = ApplyTexts;
		LanguageManager.OnLanguageChanged -= value;
	}

	private void ApplyTexts()
	{
		//IL_0156: Expected I, but got Obj
		int language = PlayerPrefs.GetInt("Language", 0);
		Font font = LanguageManager.GetFont(language);
		if (title != null)
		{
			Text text = title;
			string text2 = ((!string.IsNullOrEmpty(titleKey)) ? LanguageManager.GetText(titleKey) : "");
			text.text = text2;
			if (font != null)
			{
				title.font = font;
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181004BF0");
		List<(Text, string)>.Enumerator enumerator = default;
		UnityEngine.Object obj = default;
		string key = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				if (obj != null)
				{
					string text3 = LanguageManager.GetText(key);
					if ((object)obj == null)
					{
						break;
					}
					nint num = (nint)obj;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v456 @ r8_v8 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
					if (font != null)
					{
						((Text)obj).font = font;
					}
				}
				continue;
			}
			enumerator.Dispose();
			return;
		}
		throw new NullReferenceException();
	}

	public unsafe static MTimingBar Create(Vector2 size, Vector2 offset, Color background)
	{
		//IL_0043: Expected VT, but got Obj
		//IL_00d1: Expected VT, but got Obj
		//IL_0089: Expected I, but got Obj
		//IL_00ff: Expected I, but got Obj
		//IL_010f: Expected Obj, but got I
		//IL_03b5: Expected I, but got Obj
		//IL_026d: Expected VT, but got Ref
		//IL_0309: Expected VT, but got Ref
		Canvas canvas = Letterbox16x9.MainCanvas();
		MTimingBar mTimingBar;
		if (canvas != null)
		{
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			if (array != null)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					if (obj == null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type = default;
						throw type;
					}
				}
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v461 @ rdx_v36 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag = obj3 == null;
					Type type2 = typeFromHandle2;
					if (flag)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj4 = default;
						throw obj4;
					}
				}
				array[1] = typeFromHandle2;
				GameObject gameObject = new GameObject("MTimingBar", array);
				if ((object)gameObject != null)
				{
					Transform transform = gameObject.transform;
					bool flag2 = (object)transform == null;
					Transform transform2 = null;
					if (!flag2)
					{
						bool flag3 = (object)transform.GetType() != typeof(RectTransform);
						transform2 = null;
						if (!flag3)
						{
							transform2 = transform;
						}
						bool flag4 = (object)transform2 == null;
						nint num3 = (nint)typeof(RectTransform);
						Type[] array2 = array;
						if (flag4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							throw new IndexOutOfRangeException();
						}
					}
					if ((object)canvas != null)
					{
						Transform canvasRoot = canvas.transform;
						Transform parent = Letterbox16x9.ContentRoot(canvasRoot);
						if ((object)transform2 != null)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).offsetMin = vector;
							((RectTransform)transform2).offsetMax = vector;
							Image component = gameObject.GetComponent<Image>();
							if ((object)component != null)
							{
								object obj5 = default;
								component.color = (Color)(&obj5);
								Canvas canvas2 = gameObject.AddComponent<Canvas>();
								if ((object)canvas2 != null)
								{
									canvas2.overrideSorting = true;
									canvas2.sortingOrder = 100;
									GraphicRaycaster graphicRaycaster = gameObject.AddComponent<GraphicRaycaster>();
									mTimingBar = gameObject.AddComponent<MTimingBar>();
									if ((object)mTimingBar != null)
									{
										mTimingBar.Build(size, offset, (Color)(&obj5));
										gameObject.SetActive(value: false);
										goto IL_0438;
									}
								}
							}
						}
					}
				}
			}
			return (MTimingBar)(object)new NullReferenceException();
		}
		mTimingBar = null;
		goto IL_0438;
		IL_0438:
		return mTimingBar;
	}

	private unsafe void Build(Vector2 size, Vector2 offset, Color background)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_00ed: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_01ab: Expected VT, but got Obj
		//IL_01b4: Expected VT, but got I4
		//IL_01c5: Expected VT, but got Obj
		//IL_011b: Expected I, but got Obj
		//IL_012b: Expected Obj, but got I
		//IL_115e: Expected VT, but got I4
		//IL_116c: Expected I, but got Obj
		//IL_02b6: Expected VT, but got Obj
		//IL_02bf: Expected VT, but got I4
		//IL_02c9: Expected VT, but got Obj
		//IL_119a: Expected VT, but got I4
		//IL_1407: Expected I, but got Obj
		//IL_0305: Expected VT, but got I4
		//IL_030e: Expected VT, but got I4
		//IL_0320: Expected VT, but got Obj
		//IL_0357: Expected VT, but got I4
		//IL_0360: Expected VT, but got I4
		//IL_0368: Expected Obj, but got VT
		//IL_0372: Expected VT, but got Obj
		//IL_03d5: Expected VT, but got I4
		//IL_03de: Expected VT, but got I4
		//IL_03e4: Expected Obj, but got I
		//IL_03ec: Expected VT, but got Obj
		//IL_0407: Expected VT, but got F4
		//IL_0414: Expected VT, but got Ref
		//IL_041c: Expected I, but got Obj
		//IL_042c: Expected VT, but got I
		//IL_0457: Expected VT, but got Obj
		//IL_0481: Expected VT, but got I4
		//IL_0494: Expected VT, but got Obj
		//IL_0562: Expected VT, but got Obj
		//IL_056b: Expected VT, but got I4
		//IL_057c: Expected VT, but got Obj
		//IL_04c7: Expected I, but got Obj
		//IL_04d7: Expected Obj, but got I
		//IL_0502: Expected VT, but got I4
		//IL_11fc: Expected VT, but got Obj
		//IL_1205: Expected VT, but got I4
		//IL_141f: Expected Obj, but got VT
		//IL_066c: Expected VT, but got Obj
		//IL_0675: Expected VT, but got I4
		//IL_067f: Expected VT, but got Obj
		//IL_1241: Expected VT, but got Obj
		//IL_124a: Expected VT, but got I4
		//IL_06ad: Expected VT, but got Obj
		//IL_1274: Expected I, but got Obj
		//IL_1294: Expected F4, but got I
		//IL_12ae: Expected VT, but got I4
		//IL_12b7: Expected VT, but got I4
		//IL_12bf: Expected Obj, but got I
		//IL_06e3: Expected VT, but got Obj
		//IL_0715: Expected VT, but got I4
		//IL_071e: Expected VT, but got I4
		//IL_0731: Expected VT, but got Obj
		//IL_07e7: Expected VT, but got Obj
		//IL_0764: Expected I, but got Obj
		//IL_0774: Expected Obj, but got I
		//IL_07a7: Expected VT, but got I4
		//IL_07b0: Expected VT, but got I4
		//IL_08c9: Expected VT, but got Obj
		//IL_08d2: Expected VT, but got I4
		//IL_08e3: Expected VT, but got Obj
		//IL_0815: Expected I, but got Obj
		//IL_0825: Expected Obj, but got I
		//IL_0858: Expected VT, but got I4
		//IL_0861: Expected VT, but got I4
		//IL_1372: Expected VT, but got Obj
		//IL_137b: Expected VT, but got I4
		//IL_1389: Expected I, but got Obj
		//IL_09db: Expected VT, but got Obj
		//IL_09e4: Expected VT, but got I4
		//IL_09ee: Expected VT, but got Obj
		//IL_13bf: Expected VT, but got Obj
		//IL_13c8: Expected VT, but got I4
		//IL_13d6: Expected I, but got Obj
		//IL_0a3d: Expected VT, but got I4
		//IL_0a46: Expected VT, but got I4
		//IL_0a5a: Expected VT, but got Obj
		//IL_0abd: Expected VT, but got I4
		//IL_0ac6: Expected VT, but got I4
		//IL_0ace: Expected Obj, but got VT
		//IL_0ad8: Expected VT, but got Obj
		//IL_0b27: Expected VT, but got I4
		//IL_0b30: Expected VT, but got I4
		//IL_0b36: Expected Obj, but got I
		//IL_0b3e: Expected VT, but got Obj
		//IL_0b54: Expected I, but got Obj
		//IL_0b64: Expected VT, but got I
		//IL_0b74: Expected VT, but got I
		//IL_0b81: Expected VT, but got Ref
		//IL_0b89: Expected I, but got Obj
		//IL_0b99: Expected VT, but got I
		//IL_0bc9: Expected Obj, but got I
		//IL_0bd1: Expected VT, but got Obj
		//IL_0bed: Expected VT, but got Ref
		//IL_0bfd: Expected VT, but got I
		//IL_0c1a: Expected VT, but got Ref
		//IL_0c47: Expected VT, but got I4
		//IL_0c4f: Expected VT, but got Ref
		//IL_0c61: Expected VT, but got Obj
		//IL_0c96: Expected VT, but got I4
		//IL_0c9e: Expected VT, but got Ref
		//IL_0cad: Expected VT, but got Obj
		//IL_0cea: Expected VT, but got I4
		//IL_0cf2: Expected VT, but got Ref
		//IL_0cfa: Expected Obj, but got VT
		//IL_0d04: Expected VT, but got Obj
		//IL_0d41: Expected VT, but got I4
		//IL_0d49: Expected VT, but got Ref
		//IL_0d58: Expected VT, but got Obj
		//IL_0d95: Expected VT, but got I4
		//IL_0d9d: Expected VT, but got Ref
		//IL_0da5: Expected Obj, but got VT
		//IL_0daf: Expected VT, but got Obj
		//IL_0dec: Expected VT, but got I4
		//IL_0df4: Expected VT, but got Ref
		//IL_0e03: Expected VT, but got Obj
		//IL_0e40: Expected VT, but got I4
		//IL_0e48: Expected VT, but got Ref
		//IL_0e50: Expected Obj, but got VT
		//IL_0e5a: Expected VT, but got Obj
		//IL_0e97: Expected VT, but got I4
		//IL_0e9f: Expected VT, but got Ref
		//IL_0eae: Expected VT, but got Obj
		//IL_0eeb: Expected VT, but got I4
		//IL_0ef3: Expected VT, but got Ref
		//IL_0efb: Expected Obj, but got VT
		//IL_0f05: Expected VT, but got Obj
		//IL_0f42: Expected VT, but got I4
		//IL_0f4a: Expected VT, but got Ref
		//IL_0f59: Expected VT, but got Obj
		//IL_0f96: Expected VT, but got I4
		//IL_0f9e: Expected VT, but got Ref
		//IL_0fa6: Expected Obj, but got VT
		//IL_0fb0: Expected VT, but got Obj
		//IL_0ff0: Expected VT, but got I4
		//IL_0ff8: Expected VT, but got Ref
		//IL_1001: Expected Obj, but got I4
		//IL_100b: Expected VT, but got Obj
		//IL_1048: Expected VT, but got I4
		//IL_1050: Expected VT, but got Ref
		//IL_105f: Expected VT, but got Obj
		//IL_109a: Expected VT, but got I4
		//IL_10a2: Expected VT, but got Ref
		//IL_10a8: Expected Obj, but got I
		//IL_10b0: Expected VT, but got Obj
		//IL_10cb: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Vector2 vector = offset;
		Color color = background;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		Transform transform4;
		Vector2 vector3 = default;
		Transform transform6;
		Transform transform8;
		Vector2 vector4 = default;
		Type[] array4;
		GameObject gameObject3;
		float num4;
		Vector2 vector2;
		Type[] array2;
		Transform typeFromHandle4;
		nint num3;
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v631 @ rdx_v110 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				vector = offset;
				color = background;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v893 @ rdx_v108 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				vector = offset;
				color = background;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			GameObject gameObject = new GameObject("Bar", array);
			bool flag4 = (object)gameObject == null;
			vector = (Vector2)array;
			color = (Color)0;
			text = "Bar";
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag4)
			{
				Transform transform = gameObject.transform;
				if ((object)transform == null)
				{
					bar = null;
				}
				else
				{
					bool flag5 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform2 = null;
					if (!flag5)
					{
						transform2 = transform;
					}
					bool flag6 = (object)transform2 == null;
					array2 = array;
					color = (Color)0;
					num3 = (nint)typeof(RectTransform);
					if (flag6)
					{
						goto IL_13e4;
					}
					bar = (RectTransform)transform2;
					bool flag7 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform3 = null;
					if (!flag7)
					{
						transform3 = transform;
					}
					bool flag8 = (object)transform3 == null;
					array2 = array;
					color = (Color)0;
					transform4 = (Transform)(object)typeof(RectTransform);
					if (flag8)
					{
						goto IL_13f4;
					}
				}
				Transform transform5 = base.transform;
				bool flag9 = (object)bar == null;
				vector = (Vector2)array;
				color = (Color)0;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)this;
				if (!flag9)
				{
					bar.SetParent(transform5, worldPositionStays: false);
					bool flag10 = (object)bar == null;
					vector = (Vector2)0;
					color = (Color)0;
					text = (string)(object)transform5;
					runtimeTypeHandle = (RuntimeTypeHandle)bar;
					if (!flag10)
					{
						bar.sizeDelta = size;
						bool flag11 = (object)bar == null;
						vector = (Vector2)0;
						color = (Color)0;
						text = (string)size;
						runtimeTypeHandle = (RuntimeTypeHandle)bar;
						if (!flag11)
						{
							bar.anchoredPosition = offset;
							Image component = gameObject.GetComponent<Image>();
							RoundedSprite.Apply(component, 6f);
							bool flag12 = (object)component == null;
							num4 = 6f;
							vector = (Vector2)0;
							color = (Color)0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)component;
							if (!flag12)
							{
								vector2 = (Vector2)background.r;
								component.color = (Color)(&vector3);
								nint num5 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1415 @ r8_v21 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
								vector = (Vector2)0;
								component.raycastTarget = false;
								Type[] array3 = new Type[1];
								Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
								bool flag13 = array3 == null;
								num4 = 6f;
								color = (Color)0;
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
								if (!flag13)
								{
									if ((object)typeFromHandle3 != null)
									{
										nint num6 = (nint)array3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1433 @ rdx_v102 (Il2CppClass<System.Type[]>)+40]");
										object obj4 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj5 = default;
										bool flag14 = obj5 == null;
										num4 = 6f;
										color = (Color)0;
										Type type4 = typeFromHandle3;
										if (flag14)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											Type type5 = default;
											throw type5;
										}
									}
									array3[0] = typeFromHandle3;
									GameObject gameObject2 = new GameObject("Zones", array3);
									bool flag15 = (object)gameObject2 == null;
									num4 = 6f;
									vector = (Vector2)array3;
									color = (Color)0;
									text = "Zones";
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
									if (!flag15)
									{
										transform6 = gameObject2.transform;
										if ((object)transform6 == null)
										{
											zoneRoot = null;
											text = null;
										}
										else
										{
											bool flag16 = (object)transform6.GetType() != typeof(RectTransform);
											Transform transform7 = null;
											if (!flag16)
											{
												transform7 = transform6;
											}
											bool flag17 = (object)transform7 == null;
											num4 = 6f;
											vector = (Vector2)array3;
											color = (Color)0;
											typeFromHandle4 = (Transform)(object)typeof(RectTransform);
											if (flag17)
											{
												goto IL_140c;
											}
											zoneRoot = (RectTransform)transform7;
											bool flag18 = (object)transform6.GetType() != typeof(RectTransform);
											text = null;
											if (!flag18)
											{
												text = (string)(object)transform6;
											}
											bool flag19 = text == null;
											num4 = 6f;
											vector = (Vector2)array3;
											color = (Color)0;
											transform8 = (Transform)(object)typeof(RectTransform);
											if (flag19)
											{
												goto IL_142c;
											}
										}
										bool flag20 = (object)zoneRoot == null;
										num4 = 6f;
										vector = (Vector2)array3;
										color = (Color)0;
										runtimeTypeHandle = (RuntimeTypeHandle)zoneRoot;
										if (!flag20)
										{
											zoneRoot.SetParent(bar, worldPositionStays: false);
											runtimeTypeHandle = (RuntimeTypeHandle)zoneRoot;
											nint num7 = (nint)typeof(Vector2);
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v277 @ rax_v65 (Il2CppClass<UnityEngine.Vector2>)+B8]");
											nint num8 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v235 @ rdx_v49 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
											num4 = 0f;
											bool flag21 = (object)zoneRoot == null;
											vector = (Vector2)0;
											color = (Color)0;
											text = (string)num8;
											if (!flag21)
											{
												zoneRoot.anchorMin = vector4;
												zoneRoot.anchorMax = vector4;
												zoneRoot.offsetMin = vector4;
												zoneRoot.offsetMax = vector4;
												array4 = new Type[2];
												Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
												bool flag22 = array4 == null;
												vector2 = vector4;
												num4 = -4f;
												vector = (Vector2)0;
												color = (Color)0;
												text = null;
												runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
												if (!flag22)
												{
													if ((object)typeFromHandle5 != null)
													{
														nint num9 = (nint)array4;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1582 @ rdx_v96 (Il2CppClass<System.Type[]>)+40]");
														object obj6 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
														object obj7 = default;
														bool flag23 = obj7 == null;
														vector2 = vector4;
														num4 = -4f;
														vector = (Vector2)0;
														color = (Color)0;
														Type type6 = typeFromHandle5;
														if (flag23)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
															Type type7 = default;
															throw type7;
														}
													}
													array4[0] = typeFromHandle5;
													Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
													if ((object)typeFromHandle6 != null)
													{
														nint num10 = (nint)array4;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1610 @ rdx_v94 (Il2CppClass<System.Type[]>)+40]");
														object obj8 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
														object obj9 = default;
														bool flag24 = obj9 == null;
														vector2 = vector4;
														num4 = -4f;
														vector = (Vector2)0;
														color = (Color)0;
														Type type8 = typeFromHandle6;
														if (flag24)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
															IntPtr intPtr = default;
															throw intPtr;
														}
													}
													array4[1] = typeFromHandle6;
													gameObject3 = new GameObject("Needle", array4);
													bool flag25 = (object)gameObject3 == null;
													vector2 = vector4;
													num4 = -4f;
													vector = (Vector2)array4;
													color = (Color)0;
													text = "Needle";
													runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
													if (!flag25)
													{
														Transform transform9 = gameObject3.transform;
														if ((object)transform9 == null)
														{
															needle = null;
															text = null;
															goto IL_09b1;
														}
														bool flag26 = (object)transform9.GetType() != typeof(RectTransform);
														Transform transform10 = null;
														if (!flag26)
														{
															transform10 = transform9;
														}
														bool flag27 = (object)transform10 == null;
														vector2 = vector4;
														num4 = -4f;
														vector = (Vector2)array4;
														color = (Color)0;
														nint num11 = (nint)typeof(RectTransform);
														if (!flag27)
														{
															needle = (RectTransform)transform10;
															bool flag28 = (object)transform9.GetType() != typeof(RectTransform);
															text = null;
															if (!flag28)
															{
																text = (string)(object)transform9;
															}
															bool flag29 = text == null;
															vector2 = vector4;
															num4 = -4f;
															vector = (Vector2)array4;
															color = (Color)0;
															nint num12 = (nint)typeof(RectTransform);
															if (!flag29)
															{
																goto IL_09b1;
															}
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
															num11 = num12;
														}
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
														transform8 = transform9;
														goto IL_142c;
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_10cc;
		IL_09b1:
		bool flag30 = (object)needle == null;
		vector2 = vector4;
		num4 = -4f;
		vector = (Vector2)array4;
		color = (Color)0;
		runtimeTypeHandle = (RuntimeTypeHandle)needle;
		if (!flag30)
		{
			needle.SetParent(bar, worldPositionStays: false);
			bool flag31 = (object)needle == null;
			vector2 = vector4;
			num4 = -4f;
			vector = (Vector2)0;
			color = (Color)0;
			text = (string)(object)bar;
			runtimeTypeHandle = (RuntimeTypeHandle)needle;
			if (!flag31)
			{
				needle.anchorMax = vector4;
				needle.anchorMin = vector4;
				object obj10 = default;
				num4 = (float)obj10 + 18f;
				bool flag32 = (object)needle == null;
				vector2 = vector4;
				vector = (Vector2)0;
				color = (Color)0;
				text = (string)vector4;
				runtimeTypeHandle = (RuntimeTypeHandle)needle;
				if (!flag32)
				{
					needle.sizeDelta = vector4;
					Image component2 = gameObject3.GetComponent<Image>();
					bool flag33 = (object)component2 == null;
					vector2 = vector4;
					vector = (Vector2)0;
					color = (Color)0;
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
					if (!flag33)
					{
						nint num13 = (nint)component2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
						vector2 = (Vector2)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1687 @ r8_v34 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
						color = (Color)0;
						component2.color = (Color)(&vector3);
						nint num14 = (nint)component2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1692 @ r8_v36 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
						vector = (Vector2)0;
						component2.raycastTarget = false;
						Outline outline = gameObject3.AddComponent<Outline>();
						bool flag34 = (object)outline == null;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
						if (!flag34)
						{
							outline.effectColor = (Color)(&vector3);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
							vector2 = (Vector2)0;
							TextAnchor alignment = default;
							Text text2 = (title = NewText("Title", bar, 30, (Color)(&vector3), alignment));
							bool flag35 = (object)title == null;
							vector = (Vector2)30;
							color = (Color)(&vector3);
							text = (string)(object)text2;
							runtimeTypeHandle = (RuntimeTypeHandle)title;
							if (!flag35)
							{
								RectTransform rectTransform = title.rectTransform;
								bool flag36 = (object)rectTransform == null;
								vector = (Vector2)30;
								color = (Color)(&vector3);
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)title;
								if (!flag36)
								{
									rectTransform.anchorMin = vector4;
									bool flag37 = (object)title == null;
									vector2 = vector4;
									vector = (Vector2)0;
									color = (Color)(&vector3);
									text = (string)vector4;
									runtimeTypeHandle = (RuntimeTypeHandle)title;
									if (!flag37)
									{
										RectTransform rectTransform2 = title.rectTransform;
										bool flag38 = (object)rectTransform2 == null;
										vector2 = vector4;
										vector = (Vector2)0;
										color = (Color)(&vector3);
										text = null;
										runtimeTypeHandle = (RuntimeTypeHandle)title;
										if (!flag38)
										{
											rectTransform2.anchorMax = vector4;
											bool flag39 = (object)title == null;
											vector2 = vector4;
											vector = (Vector2)0;
											color = (Color)(&vector3);
											text = (string)vector4;
											runtimeTypeHandle = (RuntimeTypeHandle)title;
											if (!flag39)
											{
												RectTransform rectTransform3 = title.rectTransform;
												bool flag40 = (object)rectTransform3 == null;
												vector2 = vector4;
												vector = (Vector2)0;
												color = (Color)(&vector3);
												text = null;
												runtimeTypeHandle = (RuntimeTypeHandle)title;
												if (!flag40)
												{
													rectTransform3.pivot = vector4;
													bool flag41 = (object)title == null;
													vector2 = vector4;
													vector = (Vector2)0;
													color = (Color)(&vector3);
													text = (string)vector4;
													runtimeTypeHandle = (RuntimeTypeHandle)title;
													if (!flag41)
													{
														RectTransform rectTransform4 = title.rectTransform;
														bool flag42 = (object)rectTransform4 == null;
														vector2 = vector4;
														vector = (Vector2)0;
														color = (Color)(&vector3);
														text = null;
														runtimeTypeHandle = (RuntimeTypeHandle)title;
														if (!flag42)
														{
															rectTransform4.sizeDelta = vector4;
															bool flag43 = (object)title == null;
															vector2 = vector4;
															vector = (Vector2)0;
															color = (Color)(&vector3);
															text = (string)vector4;
															runtimeTypeHandle = (RuntimeTypeHandle)title;
															if (!flag43)
															{
																RectTransform rectTransform5 = title.rectTransform;
																bool flag44 = (object)rectTransform5 == null;
																vector2 = vector4;
																vector = (Vector2)0;
																color = (Color)(&vector3);
																text = null;
																runtimeTypeHandle = (RuntimeTypeHandle)title;
																if (!flag44)
																{
																	rectTransform5.anchoredPosition = vector4;
																	bool flag45 = (object)title == null;
																	vector2 = vector4;
																	vector = (Vector2)0;
																	color = (Color)(&vector3);
																	text = (string)vector4;
																	runtimeTypeHandle = (RuntimeTypeHandle)title;
																	if (!flag45)
																	{
																		title.fontStyle = FontStyle.Bold;
																		bool flag46 = (object)title == null;
																		vector2 = vector4;
																		vector = (Vector2)0;
																		color = (Color)(&vector3);
																		text = (string)1;
																		runtimeTypeHandle = (RuntimeTypeHandle)title;
																		if (!flag46)
																		{
																			GameObject gameObject4 = title.gameObject;
																			bool flag47 = (object)gameObject4 == null;
																			vector2 = vector4;
																			vector = (Vector2)0;
																			color = (Color)(&vector3);
																			text = null;
																			runtimeTypeHandle = (RuntimeTypeHandle)title;
																			if (!flag47)
																			{
																				Outline outline2 = gameObject4.AddComponent<Outline>();
																				bool flag48 = (object)outline2 == null;
																				vector2 = vector4;
																				vector = (Vector2)0;
																				color = (Color)(&vector3);
																				text = (string)0;
																				runtimeTypeHandle = (RuntimeTypeHandle)gameObject4;
																				if (!flag48)
																				{
																					outline2.effectColor = (Color)(&vector3);
																					return;
																				}
																			}
																		}
																	}
																}
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_10cc;
		IL_10cc:
		throw new NullReferenceException();
		IL_140c:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		array2 = (Type[])vector;
		transform4 = transform6;
		goto IL_13f4;
		IL_142c:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		typeFromHandle4 = transform8;
		goto IL_140c;
		IL_13e4:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		throw new IndexOutOfRangeException();
		IL_13f4:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		num3 = (nint)transform4;
		goto IL_13e4;
	}

	[IteratorStateMachine(typeof(_003CRun_003Ed__17))]
	public IEnumerator Run(List<Zone> zones, float speed, string titleKey = null, float speedVariance = 0.25f)
	{
		_003CRun_003Ed__17 obj = new _003CRun_003Ed__17(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.zones = zones;
		obj.speed = speed;
		obj.titleKey = titleKey;
		float speedVariance2 = default;
		obj.speedVariance = speedVariance2;
		return obj;
	}

	private unsafe void SetZones(List<Zone> zones)
	{
		//IL_008a: Expected I4, but got Obj
		//IL_00d6: Expected I4, but got Obj
		//IL_00d6: Expected Obj, but got I
		//IL_00db: Expected I, but got Obj
		//IL_012a: Expected I4, but got Obj
		//IL_0175: Expected I4, but got Obj
		//IL_0175: Expected Obj, but got I
		//IL_017a: Expected I, but got Obj
		//IL_0188: Expected Obj, but got I
		//IL_01e5: Expected VT, but got Obj
		//IL_0206: Expected VT, but got Obj
		//IL_0228: Expected I, but got Obj
		//IL_024c: Expected I, but got Obj
		//IL_0275: Expected Obj, but got I4
		//IL_0275: Expected Obj, but got I
		//IL_0270: Expected native int or pointer, but got Obj
		//IL_027e: Invalid comparison between VT and I4
		//IL_02e6: Expected VT, but got Obj
		//IL_0ac8: Expected I, but got Obj
		//IL_0303: Expected I, but got Obj
		//IL_0319: Expected I, but got Obj
		//IL_0332: Expected Obj, but got I4
		//IL_0332: Expected Obj, but got I
		//IL_032d: Expected native int or pointer, but got Obj
		//IL_033b: Invalid comparison between VT and I4
		//IL_094c: Expected Obj, but got I4
		//IL_094c: Expected Obj, but got I
		//IL_0947: Expected native int or pointer, but got Obj
		//IL_0951: Expected I, but got Obj
		//IL_0401: Expected I, but got Obj
		//IL_040f: Expected I, but got Obj
		//IL_0417: Expected I4, but got Obj
		//IL_0aee: Expected I, but got Obj
		//IL_0afc: Expected I, but got Obj
		//IL_0b04: Expected I4, but got Obj
		//IL_0b5d: Expected I, but got Obj
		//IL_0a02: Expected Obj, but got I4
		//IL_0a02: Expected Obj, but got I
		//IL_0a06: Expected Obj, but got VT
		//IL_04a6: Expected VT, but got Ref
		//IL_04ae: Expected I, but got Obj
		//IL_04ec: Expected I, but got Obj
		//IL_04f1: Expected I, but got Obj
		//IL_052c: Expected I4, but got Obj
		//IL_0613: Expected Obj, but got VT
		//IL_0641: Expected VT, but got Ref
		//IL_0664: Expected I, but got Obj
		//IL_06a4: Expected I, but got Obj
		//IL_06f6: Expected I, but got Obj
		//IL_0748: Expected I, but got Obj
		//IL_079a: Expected I, but got Obj
		//IL_07ec: Expected I, but got Obj
		//IL_0821: Expected Obj, but got VT
		//IL_0845: Expected I, but got Obj
		//IL_084d: Expected I4, but got VT
		//IL_086c: Expected Obj, but got I
		//IL_086c: Expected Obj, but got Ref
		//IL_0867: Expected native int or pointer, but got Obj
		//IL_0898: Expected I, but got Obj
		//IL_08f5: Expected VT, but got Ref
		bool flag = zoneObjects == null;
		IntPtr intPtr = default;
		int num = (int)(nint)intPtr;
		MTimingBar mTimingBar = this;
		if (!flag)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			UnityEngine.Object obj = default;
			while (enumerator.MoveNext())
			{
				UnityEngine.Object.Destroy(obj);
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			mTimingBar = (MTimingBar)(object)zoneObjects;
			bool flag2 = zoneObjects == null;
			num = 0;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rcx_v34 (MTimingBar)+1C]");
				_ = (nint)0 + (nint)1;
				num = (int)((MonoBehaviour)mTimingBar).m_CancellationTokenSource;
				((MonoBehaviour)mTimingBar).m_CancellationTokenSource = null;
				if ((nint)((MonoBehaviour)mTimingBar).m_CancellationTokenSource > 0)
				{
					Array.Clear((Array)(nint)((UnityEngine.Object)mTimingBar).m_CachedPtr, 0, (int)((MonoBehaviour)mTimingBar).m_CancellationTokenSource);
					nint num2 = unchecked((nint)null);
				}
				mTimingBar = (MTimingBar)(object)zoneLabels;
				if (zoneLabels != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v174 @ rcx_v34 (MTimingBar)+1C]");
					_ = (nint)0 + (nint)1;
					num = (int)((MonoBehaviour)mTimingBar).m_CancellationTokenSource;
					((MonoBehaviour)mTimingBar).m_CancellationTokenSource = null;
					if ((nint)((MonoBehaviour)mTimingBar).m_CancellationTokenSource > 0)
					{
						Array.Clear((Array)(nint)((UnityEngine.Object)mTimingBar).m_CachedPtr, 0, (int)((MonoBehaviour)mTimingBar).m_CancellationTokenSource);
						nint num2 = unchecked((nint)null);
						mTimingBar = (MTimingBar)(nint)((UnityEngine.Object)mTimingBar).m_CachedPtr;
					}
					if (zones != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18102C920");
						num = 0;
						List<Zone>.Enumerator enumerator2 = default;
						(Text, string) tuple = default;
						MTimingBar mTimingBar2 = default;
						(Text, string) tuple2 = default;
						(Text, string) tuple3 = default;
						List<object>.Enumerator enumerator3 = default;
						List<object>.Enumerator enumerator4 = default;
						List<object>.Enumerator enumerator5 = default;
						TextAnchor alignment = default;
						while (enumerator2.MoveNext())
						{
							Type[] array = new Type[2];
							Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
							bool flag3 = array == null;
							RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
							if (!flag3)
							{
								bool flag4 = (object)typeFromHandle == null;
								nint num3 = unchecked((nint)null);
								MTimingBar typeFromHandle2 = (MTimingBar)(object)typeof(RectTransform);
								if (!flag4)
								{
									nint num4 = (nint)array;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1597 @ rdx_v77 (Il2CppClass<System.Type[]>)+40]");
									num3 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1597 @ rdx_v77 (Il2CppClass<System.Type[]>)+40]");
									System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)typeFromHandle, ((Text)0, (string)num));
									bool flag5 = tuple == ((Text, string))(object)0;
									typeFromHandle2 = (MTimingBar)(object)typeFromHandle;
									mTimingBar = (MTimingBar)(object)typeFromHandle;
									if (flag5)
									{
										((List<GameObject>.Enumerator*)mTimingBar)->Dispose();
										num3 = unchecked((nint)null);
										typeFromHandle2 = mTimingBar2;
										throw mTimingBar2;
									}
								}
								if (array.Length > 0)
								{
									array[0] = typeFromHandle;
									Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
									bool flag6 = (object)typeFromHandle3 == null;
									nint num5 = unchecked((nint)null);
									if (!flag6)
									{
										nint num6 = (nint)array;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1933 @ rdx_v75 (Il2CppClass<System.Type[]>)+40]");
										System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)typeFromHandle3, ((Text)0, (string)num));
										bool flag7 = tuple2 == ((Text, string))(object)0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1933 @ rdx_v75 (Il2CppClass<System.Type[]>)+40]");
										num5 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1933 @ rdx_v75 (Il2CppClass<System.Type[]>)+40]");
										num3 = 0;
										typeFromHandle2 = (MTimingBar)(object)typeFromHandle3;
										if (flag7)
										{
											System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)typeFromHandle2, ((Text)num3, (string)num));
											num5 = unchecked((nint)null);
											throw tuple3;
										}
									}
									if (array.Length > 1)
									{
										array[1] = typeFromHandle3;
										GameObject gameObject = new GameObject("Zone", array);
										if ((object)gameObject != null)
										{
											Transform transform = gameObject.transform;
											bool flag8 = (object)transform == null;
											nint num2 = unchecked((nint)null);
											num5 = (nint)typeof(RectTransform);
											num = (int)array;
											if (flag8)
											{
												throw new NullReferenceException();
											}
											bool flag9 = (object)transform.GetType() != typeof(RectTransform);
											Transform transform2 = null;
											if (!flag9)
											{
												transform2 = transform;
											}
											bool flag10 = (object)transform2 == null;
											num2 = unchecked((nint)null);
											num5 = (nint)typeof(RectTransform);
											num = (int)array;
											NullReferenceException ex = (NullReferenceException)(object)transform;
											if (!flag10)
											{
												transform2.SetParent(zoneRoot, worldPositionStays: false);
												((RectTransform)transform2).anchorMin = (Vector2)enumerator3;
												((RectTransform)transform2).anchorMax = (Vector2)enumerator3;
												((RectTransform)transform2).offsetMin = (Vector2)enumerator3;
												((RectTransform)transform2).offsetMax = (Vector2)enumerator3;
												Image component = gameObject.GetComponent<Image>();
												bool flag11 = (object)component == null;
												num2 = unchecked((nint)null);
												num5 = 0;
												num = 0;
												if (!flag11)
												{
													component.color = (Color)(&enumerator4);
													nint num7 = (nint)component;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2067 @ r8_v36 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
													num = 0;
													component.raycastTarget = false;
													List<object> list = (List<object>)(object)zoneObjects;
													bool flag12 = zoneObjects == null;
													num2 = unchecked((nint)null);
													num5 = unchecked((nint)null);
													if (!flag12)
													{
														int version = list._version + 1;
														list._version = version;
														num = (int)list._items;
														num2 = list._size;
														bool flag13 = list._items == null;
														num5 = 0;
														if (!flag13)
														{
															int size = list._size;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1905 @ r8_v4 (System.Int32)+18]");
															if ((nint)size >= (nint)0)
															{
																((List<object>)(object)zoneObjects).AddWithResize((object)gameObject);
																num = 0;
															}
															else
															{
																int size2 = list._size + 1;
																list._size = size2;
																int size3 = list._size;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1905 @ r8_v4 (System.Int32)+18]");
																bool flag14 = (nint)size3 >= (nint)0;
																num5 = 0;
																if (flag14)
																{
																	throw new IndexOutOfRangeException();
																}
															}
															Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm7,8\"");
															if (!string.IsNullOrEmpty((string)enumerator5))
															{
																Text text = NewText("Label", transform2, 22, (Color)(&enumerator4), alignment);
																bool flag15 = (object)text == null;
																num2 = (nint)(&enumerator4);
																num5 = (nint)transform2;
																num = 22;
																if (flag15)
																{
																	throw new NullReferenceException();
																}
																RectTransform rectTransform = text.rectTransform;
																bool flag16 = (object)rectTransform == null;
																num2 = (nint)(&enumerator4);
																num5 = unchecked((nint)null);
																num = 22;
																if (flag16)
																{
																	throw new NullReferenceException();
																}
																rectTransform.anchorMin = (Vector2)enumerator3;
																RectTransform rectTransform2 = text.rectTransform;
																bool flag17 = (object)rectTransform2 == null;
																num2 = (nint)(&enumerator4);
																num5 = unchecked((nint)null);
																num = 0;
																if (flag17)
																{
																	throw new NullReferenceException();
																}
																rectTransform2.anchorMax = (Vector2)enumerator3;
																RectTransform rectTransform3 = text.rectTransform;
																bool flag18 = (object)rectTransform3 == null;
																num2 = (nint)(&enumerator4);
																num5 = unchecked((nint)null);
																num = 0;
																if (flag18)
																{
																	throw new NullReferenceException();
																}
																rectTransform3.pivot = (Vector2)enumerator3;
																RectTransform rectTransform4 = text.rectTransform;
																bool flag19 = (object)rectTransform4 == null;
																num2 = (nint)(&enumerator4);
																num5 = unchecked((nint)null);
																num = 0;
																if (flag19)
																{
																	throw new NullReferenceException();
																}
																rectTransform4.sizeDelta = (Vector2)enumerator3;
																RectTransform rectTransform5 = text.rectTransform;
																bool flag20 = (object)rectTransform5 == null;
																num2 = (nint)(&enumerator4);
																num5 = unchecked((nint)null);
																num = 0;
																if (flag20)
																{
																	throw new NullReferenceException();
																}
																rectTransform5.anchoredPosition = (Vector2)enumerator3;
																(Text, string) tuple4 = (text, (string)enumerator5);
																bool flag21 = zoneLabels == null;
																num2 = 0;
																num5 = (nint)text;
																num = (int)enumerator5;
																if (flag21)
																{
																	throw new NullReferenceException();
																}
																System.Runtime.CompilerServices.Unsafe.Write((void*)(nint)zoneLabels, ((Text)(&enumerator4), (string)0));
																GameObject gameObject2 = text.gameObject;
																bool flag22 = (object)gameObject2 == null;
																num2 = 0;
																num5 = unchecked((nint)null);
																num = 0;
																if (flag22)
																{
																	throw new NullReferenceException();
																}
																Outline outline = gameObject2.AddComponent<Outline>();
																bool flag23 = (object)outline == null;
																num2 = 0;
																num5 = 0;
																num = 0;
																if (flag23)
																{
																	throw new NullReferenceException();
																}
																outline.effectColor = (Color)(&enumerator4);
																num2 = 0;
																num = 0;
															}
															continue;
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												ex = (NullReferenceException)((Text)num5, (string)num);
											}
										}
										throw new NullReferenceException();
									}
									throw new IndexOutOfRangeException();
								}
								throw new IndexOutOfRangeException();
							}
							throw new NullReferenceException();
						}
						enumerator2.Dispose();
						bool flag24 = (object)needle == null;
						mTimingBar = (MTimingBar)(object)needle;
						if (!flag24)
						{
							needle.SetAsLastSibling();
							return;
						}
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private unsafe static Text NewText(string name, Transform parent, int size, Color color, TextAnchor alignment)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_0042: Expected VT, but got Obj
		//IL_0075: Expected I, but got Obj
		//IL_0085: Expected Obj, but got I
		//IL_00ae: Expected VT, but got Obj
		//IL_00ff: Expected VT, but got Obj
		//IL_012d: Expected I, but got Obj
		//IL_013d: Expected Obj, but got I
		//IL_01d6: Expected I4, but got Obj
		//IL_01df: Expected VT, but got I4
		//IL_01ef: Expected VT, but got Obj
		//IL_0221: Expected I4, but got Obj
		//IL_022a: Expected VT, but got I4
		//IL_0237: Expected VT, but got Obj
		//IL_028a: Expected VT, but got I4
		//IL_0290: Expected Obj, but got I
		//IL_0298: Expected VT, but got Obj
		//IL_02c0: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		int num = size;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v155 @ rdx_v26 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				num = size;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
				if ((object)typeFromHandle2 != null)
				{
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v318 @ rdx_v24 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					num = size;
					Type type2 = typeFromHandle2;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj4 = default;
						throw obj4;
					}
				}
				if (array.Length > 1)
				{
					array[1] = typeFromHandle2;
					GameObject gameObject = new GameObject(name, array);
					bool flag4 = (object)gameObject == null;
					num = (int)array;
					Color color2 = (Color)0;
					text = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						num = (int)array;
						color2 = (Color)0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							transform.SetParent(parent, worldPositionStays: false);
							Text component = gameObject.GetComponent<Text>();
							bool flag6 = (object)component == null;
							num = 0;
							color2 = (Color)0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag6)
							{
								component.fontSize = size;
								object obj5 = default;
								component.color = (Color)(&obj5);
								TextAnchor alignment2 = default;
								component.alignment = alignment2;
								component.horizontalOverflow = HorizontalWrapMode.Overflow;
								component.verticalOverflow = VerticalWrapMode.Overflow;
								component.raycastTarget = false;
								return component;
							}
						}
					}
					goto IL_0306;
				}
			}
			return (Text)(object)new IndexOutOfRangeException();
		}
		goto IL_0306;
		IL_0306:
		throw new NullReferenceException();
	}

	private static void Stretch(RectTransform rect, float inset)
	{
		Vector2 vector = default;
		rect.anchorMin = vector;
		rect.anchorMax = vector;
		rect.offsetMin = vector;
		rect.offsetMax = vector;
	}

	public MTimingBar()
	{
		List<(Text, string)> list = new List<(Text, string)>();
		zoneLabels = list;
		zoneObjects = new List<GameObject>();
	}
}

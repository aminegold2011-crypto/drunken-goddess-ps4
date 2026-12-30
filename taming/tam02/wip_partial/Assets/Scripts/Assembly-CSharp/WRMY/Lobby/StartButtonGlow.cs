using System;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	[DisallowMultipleComponent]
	public class StartButtonGlow : MonoBehaviour
	{
		[Tooltip("Seconds for one bright-dim breath")]
		public float pulsePeriod = 1.6f;

		[Tooltip("Strongest white overlay (0-1). Keep it low: it should be a hint, not a flash")]
		[Range(0f, 1f)]
		public float pulseAlpha = 0.22f;

		[Tooltip("Seconds the light band takes to cross the button")]
		public float shineTime = 0.75f;

		[Tooltip("Seconds between two light bands")]
		public float shineGap = 1.9f;

		[Range(0f, 1f)]
		public float shineAlpha = 0.5f;

		[Tooltip("Light band width, relative to the button height")]
		public float shineWidth = 0.45f;

		public float shineAngle = 20f;

		private Image _pulse;

		private Image _shineBand;

		private RectTransform _shineRoot;

		private float _t;

		private static Sprite _bandSprite;

		public static void SetOn(Button button, bool on)
		{
			if (!(button != null))
			{
				return;
			}
			StartButtonGlow component = button.GetComponent<StartButtonGlow>();
			if (on)
			{
				if (component == null)
				{
					GameObject gameObject = button.gameObject;
					StartButtonGlow startButtonGlow = gameObject.AddComponent<StartButtonGlow>();
				}
			}
			else if (component != null)
			{
				UnityEngine.Object.Destroy(component);
			}
		}

		private unsafe void Start()
		{
			//IL_002b: Expected Obj, but got I4
			//IL_005a: Expected Obj, but got I4
			//IL_0141: Expected Obj, but got I4
			//IL_0087: Expected Obj, but got I4
			//IL_015f: Expected F4, but got I
			//IL_016e: Expected VT, but got Ref
			//IL_011a: Expected Obj, but got I4
			//IL_01c8: Expected Obj, but got I4
			//IL_0298: Expected Obj, but got I4
			//IL_01f3: Expected Obj, but got I4
			//IL_02b3: Expected I, but got Obj
			//IL_02c3: Expected F4, but got I
			//IL_02d3: Expected Obj, but got I
			//IL_02e0: Expected VT, but got Ref
			//IL_0341: Expected Obj, but got I
			//IL_077f: Expected Obj, but got I4
			//IL_07bb: Expected Obj, but got I4
			//IL_0470: Expected Obj, but got I4
			//IL_04b7: Expected Obj, but got I4
			//IL_04fc: Expected Obj, but got I4
			//IL_07f7: Expected Obj, but got I4
			//IL_0592: Unknown result type (might be due to invalid IL or missing references)
			//IL_0597: Expected Obj, but got Unknown
			//IL_05b0: Expected VT, but got Ref
			//IL_05d3: Expected VT, but got Ref
			//IL_05f7: Expected F4, but got I4
			//IL_0600: Expected Obj, but got I4
			//IL_0608: Expected Obj, but got Ref
			//IL_061e: Expected I, but got Obj
			//IL_062e: Expected F4, but got I
			//IL_063e: Expected Obj, but got I
			//IL_064d: Expected VT, but got Ref
			//IL_0672: Expected F4, but got I4
			//IL_06ad: Expected F4, but got I4
			//IL_06b6: Expected Obj, but got I4
			//IL_06f0: Expected F4, but got I4
			//IL_06f9: Expected Obj, but got I4
			Image component = GetComponent<Image>();
			Transform parent = base.transform;
			Image pulse = MakeImage("StartGlow_Pulse", parent);
			_pulse = pulse;
			bool flag = component != null;
			object obj = 0;
			bool flag2 = false;
			if (!flag)
			{
				goto IL_0128;
			}
			bool flag3 = (object)component == null;
			obj = 0;
			UnityEngine.Object obj2 = null;
			float pixelsPerUnitMultiplier = default;
			if (!flag3)
			{
				bool flag4 = (object)_pulse == null;
				obj = 0;
				obj2 = null;
				if (!flag4)
				{
					_pulse.sprite = component.sprite;
					_pulse.type = component.m_Type;
					_pulse.preserveAspect = component.m_PreserveAspect;
					pixelsPerUnitMultiplier = component.m_PixelsPerUnitMultiplier;
					_pulse.pixelsPerUnitMultiplier = component.m_PixelsPerUnitMultiplier;
					_pulse.fillCenter = true;
					obj = 0;
					flag2 = true;
					goto IL_0128;
				}
			}
			goto IL_071b;
			IL_083e:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			NullReferenceException ex2;
			NullReferenceException ex = ex2;
			goto IL_0826;
			IL_0826:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			NullReferenceException ex3 = ex;
			goto IL_081b;
			IL_081b:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			return;
			IL_0128:
			bool flag5 = (object)_pulse == null;
			obj2 = (UnityEngine.Object)flag2;
			float num2 = default;
			Image image;
			float num3;
			float num;
			if (!flag5)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
				num = 0f;
				_pulse.color = (Color)(&num2);
				Transform parent2 = base.transform;
				image = MakeImage("StartGlow_Shine", parent2);
				if (component != null)
				{
					bool flag6 = (object)component == null;
					obj = 0;
					obj2 = null;
					if (!flag6)
					{
						bool flag7 = (object)image == null;
						obj = 0;
						obj2 = null;
						if (!flag7)
						{
							image.sprite = component.sprite;
							image.type = component.m_Type;
							image.preserveAspect = component.m_PreserveAspect;
							num3 = component.m_PixelsPerUnitMultiplier;
							image.pixelsPerUnitMultiplier = component.m_PixelsPerUnitMultiplier;
							image.fillCenter = true;
							goto IL_02ab;
						}
					}
				}
				else
				{
					bool flag8 = (object)image == null;
					num3 = pixelsPerUnitMultiplier;
					obj = 0;
					obj2 = null;
					if (!flag8)
					{
						goto IL_02ab;
					}
				}
			}
			goto IL_071b;
			IL_02ab:
			nint num4 = (nint)image;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
			num = 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v584 @ r8_v13 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
			obj = 0;
			image.color = (Color)(&num2);
			GameObject gameObject = image.gameObject;
			bool flag9 = (object)gameObject == null;
			pixelsPerUnitMultiplier = num3;
			obj2 = null;
			if (!flag9)
			{
				Mask mask = gameObject.AddComponent<Mask>();
				bool flag10 = (object)mask == null;
				pixelsPerUnitMultiplier = num3;
				obj2 = (UnityEngine.Object)0;
				if (!flag10)
				{
					mask.showMaskGraphic = false;
					Transform transform = image.transform;
					if ((object)transform == null)
					{
						_shineRoot = null;
					}
					else
					{
						bool flag11 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag11)
						{
							transform2 = transform;
						}
						bool flag12 = (object)transform2 == null;
						pixelsPerUnitMultiplier = num3;
						obj = 0;
						ex3 = (NullReferenceException)(object)typeof(RectTransform);
						if (flag12)
						{
							goto IL_081b;
						}
						_shineRoot = (RectTransform)transform2;
						bool flag13 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform3 = null;
						if (!flag13)
						{
							transform3 = transform;
						}
						bool flag14 = (object)transform3 == null;
						pixelsPerUnitMultiplier = num3;
						obj = 0;
						ex = (NullReferenceException)(object)typeof(RectTransform);
						if (flag14)
						{
							goto IL_0826;
						}
					}
					Image image2 = (_shineBand = MakeImage("Band", _shineRoot));
					Sprite sprite = BandSprite();
					bool flag15 = (object)_shineBand == null;
					pixelsPerUnitMultiplier = num3;
					obj = 0;
					obj2 = image2;
					if (!flag15)
					{
						_shineBand.sprite = sprite;
						bool flag16 = (object)_shineBand == null;
						pixelsPerUnitMultiplier = num3;
						obj = 0;
						obj2 = sprite;
						if (!flag16)
						{
							Transform transform4 = _shineBand.transform;
							bool flag17 = (object)transform4 == null;
							pixelsPerUnitMultiplier = num3;
							obj = 0;
							obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
							if (!flag17)
							{
								bool flag18 = (object)transform4.GetType() != typeof(RectTransform);
								Transform transform5 = null;
								if (!flag18)
								{
									transform5 = transform4;
								}
								bool flag19 = (object)transform5 == null;
								pixelsPerUnitMultiplier = num3;
								obj = 0;
								obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
								ex2 = (NullReferenceException)(object)transform4;
								if (flag19)
								{
									goto IL_083e;
								}
								Vector2 vector = default;
								((RectTransform)transform5).pivot = vector;
								((RectTransform)transform5).anchorMax = vector;
								((RectTransform)transform5).anchorMin = vector;
								float num5 = shineAngle;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
								object obj3 = num5 ^ 0;
								float num6 = (float)obj3 * ((float)Math.PI / 180f);
								num = Quaternion.Euler((Vector3)(&num2)).x;
								Vector2 vector2 = default;
								transform5.localRotation = (Quaternion)(&vector2);
								Image shineBand = _shineBand;
								bool flag20 = (object)_shineBand == null;
								pixelsPerUnitMultiplier = 0f;
								obj = 0;
								obj2 = (UnityEngine.Object)(&vector2);
								if (!flag20)
								{
									nint num7 = (nint)shineBand;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
									num = 0f;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v742 @ r8_v23 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
									obj = 0;
									_shineBand.color = (Color)(&num2);
									Transform transform6 = image.transform;
									bool flag21 = (object)transform6 == null;
									pixelsPerUnitMultiplier = 0f;
									obj2 = null;
									if (!flag21)
									{
										transform6.SetSiblingIndex(0);
										bool flag22 = (object)_pulse == null;
										pixelsPerUnitMultiplier = 0f;
										obj = 0;
										obj2 = null;
										if (!flag22)
										{
											Transform transform7 = _pulse.transform;
											bool flag23 = (object)transform7 == null;
											pixelsPerUnitMultiplier = 0f;
											obj = 0;
											obj2 = null;
											if (!flag23)
											{
												transform7.SetSiblingIndex(0);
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
			goto IL_071b;
			IL_071b:
			ex2 = new NullReferenceException();
			goto IL_083e;
		}

		private unsafe void Update()
		{
			//IL_0446: Expected Obj, but got I4
			//IL_0090: Expected I, but got Obj
			//IL_00a0: Expected Obj, but got I
			//IL_00af: Expected VT, but got Ref
			//IL_012c: Expected Obj, but got I4
			//IL_0177: Expected Obj, but got I4
			//IL_0482: Expected Obj, but got I4
			//IL_01ce: Expected VT, but got F4
			//IL_0325: Expected F4, but got I4
			//IL_023b: Expected Obj, but got F4
			//IL_0244: Expected Obj, but got I4
			//IL_0549: Unknown result type (might be due to invalid IL or missing references)
			//IL_054e: Expected F4, but got Unknown
			//IL_05a8: Expected VT, but got F4
			//IL_05f7: Expected Obj, but got I4
			//IL_05ff: Expected Obj, but got F4
			//IL_0608: Expected Obj, but got I4
			//IL_025a: Expected I, but got Obj
			//IL_026a: Expected F4, but got I
			//IL_027a: Expected Obj, but got I
			//IL_028a: Expected Obj, but got I
			//IL_0292: Expected Obj, but got Ref
			//IL_0357: Expected I, but got Obj
			//IL_0367: Expected Obj, but got I
			//IL_0377: Expected Obj, but got I
			//IL_0380: Expected Obj, but got I4
			//IL_0390: Expected Obj, but got Ref
			if (!(_pulse != null))
			{
				return;
			}
			float unscaledDeltaTime = Time.unscaledDeltaTime;
			float num = pulsePeriod;
			float num2 = (_t = unscaledDeltaTime + _t);
			bool flag = 0.1f > pulsePeriod;
			float num3 = 0.1f;
			if (!flag)
			{
				num3 = pulsePeriod;
			}
			Image pulse = _pulse;
			float num4 = num2 / num3;
			float num5 = num4 * (float)Math.PI;
			float num6 = num5 + num5;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2F30");
			float num7 = num6 * 0.5f;
			float num8 = 0.5f - num7;
			float num9 = num8 * pulseAlpha;
			bool flag2 = (object)_pulse == null;
			UnityEngine.Object obj = null;
			object obj2 = 0;
			NullReferenceException ex;
			if (!flag2)
			{
				nint num10 = (nint)pulse;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v265 @ r8_v5 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
				obj2 = 0;
				float num11 = default;
				_pulse.color = (Color)(&num11);
				bool flag3 = (object)_shineRoot == null;
				float num12 = default;
				num7 = num12;
				obj = _shineRoot;
				if (!flag3)
				{
					Rect rect = _shineRoot.rect;
					float num13 = num12 * shineWidth;
					bool flag4 = (object)_shineBand == null;
					num7 = num12;
					obj = _shineRoot;
					obj2 = 0;
					if (!flag4)
					{
						Transform transform = _shineBand.transform;
						bool flag5 = (object)transform == null;
						num7 = num12;
						obj = (UnityEngine.Object)(object)typeof(RectTransform);
						obj2 = 0;
						if (!flag5)
						{
							bool flag6 = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag6)
							{
								transform2 = transform;
							}
							bool flag7 = (object)transform2 == null;
							num7 = num12;
							obj = (UnityEngine.Object)(object)typeof(RectTransform);
							obj2 = 0;
							ex = (NullReferenceException)(object)transform;
							if (!flag7)
							{
								((RectTransform)transform2).sizeDelta = (Vector2)num12;
								num9 = shineGap + shineTime;
								bool flag8 = 0.01f > shineTime;
								float num14 = 0.01f;
								if (!flag8)
								{
									num14 = shineTime;
								}
								num7 = _t;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3B70");
								float num15 = _t / num14;
								if (1f < num15)
								{
									Image shineBand = _shineBand;
									bool flag9 = (object)_shineBand == null;
									obj = (UnityEngine.Object)num12;
									obj2 = 0;
									if (flag9)
									{
										goto IL_039f;
									}
									nint num16 = (nint)shineBand;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
									num7 = 0f;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v508 @ r8_v13 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
									object obj3 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v508 @ r8_v13 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
									object obj4 = 0;
									object obj5 = (object)(&num11);
								}
								else
								{
									float num17 = num13 * 1.5f;
									float num18 = num12 * 0.5f;
									float num19 = num18 + num17;
									float num20;
									if (0f > num15)
									{
										num20 = 0f;
									}
									else
									{
										num20 = ((num15 > 1f) ? 1f : num15);
									}
									float num21 = num20 * -2f;
									float num22 = num20 * 3f;
									float num23 = num21 * num20;
									float num24 = num22 * num20;
									float num25 = num23 * num20;
									num9 = num25 + num24;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
									num = num19 ^ 0;
									float num26 = 1f - num9;
									float num27 = num26 * 0f;
									float num28 = num27 + num9;
									if (0f > num28 || num28 > 1f)
									{
									}
									((RectTransform)transform2).anchoredPosition = (Vector2)num12;
									float num29 = num15 * (float)Math.PI;
									Image shineBand2 = _shineBand;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
									num7 = num29 * shineAlpha;
									bool flag10 = (object)_shineBand == null;
									object obj6 = 0;
									obj = (UnityEngine.Object)num12;
									obj2 = 0;
									if (flag10)
									{
										goto IL_039f;
									}
									nint num30 = (nint)shineBand2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v617 @ r8_v11 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
									object obj3 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v617 @ r8_v11 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
									object obj4 = 0;
									obj6 = 0;
									num9 = num12;
									object obj5 = (object)(&num11);
									Image shineBand = _shineBand;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v541 @ rax_v16 (should have been resolved before IL gen)");
								return;
							}
							goto IL_0625;
						}
					}
				}
			}
			goto IL_039f;
			IL_0625:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			return;
			IL_039f:
			ex = new NullReferenceException();
			goto IL_0625;
		}

		private void OnDestroy()
		{
			if (_pulse != null)
			{
				GameObject obj = _pulse.gameObject;
				UnityEngine.Object.Destroy(obj);
			}
			if (_shineRoot != null)
			{
				GameObject obj2 = _shineRoot.gameObject;
				UnityEngine.Object.Destroy(obj2);
			}
		}

		private static Image MakeImage(string name, Transform parent)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_006d: Expected I, but got Obj
			//IL_007d: Expected Obj, but got I
			//IL_009e: Expected VT, but got Obj
			//IL_00ef: Expected VT, but got Obj
			//IL_011d: Expected I, but got Obj
			//IL_012d: Expected Obj, but got I
			//IL_01be: Expected I, but got Obj
			//IL_01c7: Expected Obj, but got I4
			//IL_01d7: Expected VT, but got Obj
			//IL_0209: Expected I, but got Obj
			//IL_0212: Expected Obj, but got I4
			//IL_021f: Expected VT, but got Obj
			//IL_0251: Expected I, but got Obj
			//IL_025a: Expected Obj, but got I4
			//IL_0267: Expected VT, but got Obj
			//IL_02a8: Expected I, but got Obj
			//IL_02b1: Expected Obj, but got I4
			//IL_02c7: Expected VT, but got Obj
			//IL_03fd: Expected I, but got Obj
			//IL_0406: Expected Obj, but got I4
			//IL_0414: Expected I, but got Obj
			//IL_0454: Expected I, but got Obj
			//IL_033c: Expected I, but got Obj
			//IL_0345: Expected Obj, but got I4
			//IL_034b: Expected Obj, but got I
			//IL_0353: Expected VT, but got Obj
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (flag)
			{
				goto IL_0374;
			}
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v205 @ rdx_v32 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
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
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v395 @ rdx_v30 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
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
					bool flag4 = (object)parent == null;
					nint num3 = (nint)array;
					object obj5 = 0;
					text = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						GameObject gameObject2 = parent.gameObject;
						bool flag5 = (object)gameObject2 == null;
						num3 = (nint)array;
						obj5 = 0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)parent;
						if (!flag5)
						{
							int layer = gameObject2.layer;
							bool flag6 = (object)gameObject == null;
							num3 = (nint)array;
							obj5 = 0;
							text = null;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
							if (!flag6)
							{
								gameObject.layer = layer;
								Transform transform = gameObject.transform;
								bool flag7 = (object)transform == null;
								num3 = unchecked((nint)null);
								obj5 = 0;
								text = (string)(object)typeof(RectTransform);
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag7)
								{
									bool flag8 = (object)transform.GetType() != typeof(RectTransform);
									Transform transform2 = null;
									if (!flag8)
									{
										transform2 = transform;
									}
									bool flag9 = (object)transform2 == null;
									num3 = unchecked((nint)null);
									obj5 = 0;
									nint num4 = (nint)typeof(RectTransform);
									if (flag9)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
										goto IL_03b9;
									}
									transform2.SetParent(parent, worldPositionStays: false);
									Vector2 vector = default;
									((RectTransform)transform2).anchorMin = vector;
									((RectTransform)transform2).anchorMax = vector;
									nint num5 = (nint)typeof(Vector2);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v562 @ rax_v36 (Il2CppClass<UnityEngine.Vector2>)+B8]");
									nint num6 = 0;
									((RectTransform)transform2).offsetMax = vector;
									((RectTransform)transform2).offsetMin = vector;
									Image component = gameObject.GetComponent<Image>();
									bool flag10 = (object)component == null;
									num3 = unchecked((nint)null);
									obj5 = 0;
									text = (string)0;
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
									if (!flag10)
									{
										component.raycastTarget = false;
										return component;
									}
								}
							}
						}
					}
					goto IL_0374;
				}
			}
			goto IL_03b9;
			IL_0374:
			throw new NullReferenceException();
			IL_03b9:
			return (Image)(object)new IndexOutOfRangeException();
		}

		private static void CopyShape(Image source, Image target)
		{
			if (source != null)
			{
				target.sprite = source.sprite;
				target.type = source.m_Type;
				target.preserveAspect = source.m_PreserveAspect;
				target.pixelsPerUnitMultiplier = source.m_PixelsPerUnitMultiplier;
				target.fillCenter = true;
			}
		}

		private unsafe static Sprite BandSprite()
		{
			//IL_0095: Expected I, but got Obj
			//IL_00b0: Expected Obj, but got I4
			//IL_00be: Expected I, but got Obj
			//IL_00fa: Expected F4, but got I4
			//IL_0208: Expected Obj, but got I4
			//IL_0108: Unknown result type (might be due to invalid IL or missing references)
			//IL_010d: Expected Obj, but got Unknown
			//IL_01aa: Expected VT, but got Ref
			if (_bandSprite == null)
			{
				bool mipChain = default;
				Texture2D texture2D = new Texture2D(64, 4, TextureFormat.RGBA32, mipChain);
				if ((object)texture2D != null)
				{
					texture2D.wrapMode = TextureWrapMode.Clamp;
					texture2D.name = "StartGlowBand";
					Color32[] array = new Color32[256];
					nint num = unchecked((nint)null);
					TextureFormat textureFormat = TextureFormat.RGBA32;
					nint num2 = 256;
					object obj = 0;
					nint num3 = (nint)typeof(Color32[]);
					TextureFormat textureFormat2 = default;
					object obj2 = default;
					Vector2 pivot = default;
					while (true)
					{
						float num4 = (float)num + 0.5f;
						float num5 = num4 * (1f / 64f);
						float num6 = num5 + num5;
						float num7 = num6 - 1f;
						float num8 = num7 * num7;
						float num9 = 1f - num8;
						if (!(0f > num9))
						{
							if (num9 > 1f)
							{
								num9 = 1f;
							}
						}
						else
						{
							num9 = 0f;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2060");
						float num10 = num9 * 255f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
						obj = 0;
						while (array != null)
						{
							obj++;
							num2 = num + 64;
							_ = 65535;
							if ((nint)obj < 4)
							{
								continue;
							}
							goto IL_013e;
						}
						break;
						IL_013e:
						num++;
						bool flag = num < 64;
						textureFormat = textureFormat2;
						num3 = num2;
						if (!flag)
						{
							texture2D.SetPixels32(array);
							texture2D.Apply();
							Sprite bandSprite = Sprite.Create(texture2D, (Rect)(&obj2), pivot, 100f);
							_bandSprite = bandSprite;
							return _bandSprite;
						}
					}
				}
				return (Sprite)(object)new NullReferenceException();
			}
			return _bandSprite;
		}
	}
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

[DefaultExecutionOrder(10000)]
public class Letterbox16x9 : MonoBehaviour
{
	[Serializable]
	[CompilerGenerated]
	private sealed class _003C_003Ec
	{
		public static readonly _003C_003Ec _003C_003E9;

		public static UnityAction<Scene, LoadSceneMode> _003C_003E9__11_0;

		public static Predicate<Camera> _003C_003E9__14_0;

		static _003C_003Ec()
		{
			_003C_003Ec obj = new _003C_003Ec();
			_003C_003E9 = obj;
		}

		internal void _003CBoot_003Eb__11_0(Scene scene, LoadSceneMode mode)
		{
			instance.Scan();
		}

		internal bool _003CLateUpdate_003Eb__14_0(Camera c)
		{
			return c == null;
		}
	}

	private const float TargetAspect = 1.7777778f;

	private static Letterbox16x9 instance;

	private readonly Dictionary<Canvas, RectTransform> frames;

	private readonly HashSet<Camera> cameras;

	private readonly List<Canvas> deadCanvases;

	private Canvas barsCanvas;

	private RectTransform barA;

	private RectTransform barB;

	private Rect viewport;

	private int lastWidth;

	private int lastHeight;

	[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
	private static void Boot()
	{
		GameObject gameObject = new GameObject("Letterbox16x9");
		UnityEngine.Object.DontDestroyOnLoad(gameObject);
		Letterbox16x9 letterbox16x = gameObject.AddComponent<Letterbox16x9>();
		instance = letterbox16x;
		instance.BuildBars();
		instance.UpdateViewport();
		UnityAction<Scene, LoadSceneMode> value = _003C_003Ec._003C_003E9__11_0;
		if (_003C_003Ec._003C_003E9__11_0 == null)
		{
			value = (_003C_003Ec._003C_003E9__11_0 = (UnityAction<Scene, LoadSceneMode>)(object)(UnityAction<Scene, System.Int32Enum>)((Scene scene, LoadSceneMode mode) =>
			{
				instance.Scan();
			}));
		}
		SceneManager.sceneLoaded += value;
	}

	public static Transform ContentRoot(Transform canvasRoot)
	{
		if (!(canvasRoot != null) || !(instance != null))
		{
			goto IL_0167;
		}
		if ((object)canvasRoot != null)
		{
			Canvas component = canvasRoot.GetComponent<Canvas>();
			if (!(component != null))
			{
				goto IL_0167;
			}
			if ((object)instance != null)
			{
				instance.Wrap(component);
				Letterbox16x9 letterbox16x = instance;
				if ((object)instance != null && letterbox16x.frames != null)
				{
					if (((Dictionary<object, object>)(object)letterbox16x.frames).TryGetValue((object)component, out object value) && (UnityEngine.Object)value != null)
					{
						return (Transform)value;
					}
					goto IL_0167;
				}
			}
		}
		return (Transform)(object)new NullReferenceException();
		IL_0167:
		return canvasRoot;
	}

	public static Canvas MainCanvas()
	{
		//IL_001c: Expected Obj, but got I4
		//IL_0025: Expected Obj, but got I4
		//IL_01ae: Unknown result type (might be due to invalid IL or missing references)
		//IL_01b3: Expected Obj, but got Unknown
		Canvas[] array = UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None);
		object obj = 0;
		object obj2 = 0;
		while (true)
		{
			if ((nint)obj2 < array.Length)
			{
				if ((nint)obj >= array.Length)
				{
					break;
				}
				if (array[obj].isRootCanvas && array[obj].renderMode == RenderMode.ScreenSpaceOverlay)
				{
					if (instance != null)
					{
						Letterbox16x9 letterbox16x = instance;
						if (array[obj] == letterbox16x.barsCanvas)
						{
							goto IL_01a5;
						}
					}
					CanvasScaler component = array[obj].GetComponent<CanvasScaler>();
					if (component != null && component.m_UiScaleMode == CanvasScaler.ScaleMode.ScaleWithScreenSize)
					{
						return array[obj];
					}
				}
				goto IL_01a5;
			}
			return null;
			IL_01a5:
			obj++;
			obj2 = obj;
		}
		return (Canvas)(object)new IndexOutOfRangeException();
	}

	private unsafe void LateUpdate()
	{
		//IL_005f: Expected Obj, but got Ref
		//IL_0419: Expected Obj, but got Ref
		//IL_00c8: Expected VT, but got Ref
		//IL_02d4: Expected I4, but got Obj
		//IL_02d4: Expected Obj, but got I
		//IL_04ec: Expected I, but got Obj
		//IL_0502: Expected Obj, but got I
		int width = Screen.width;
		if (width == lastWidth)
		{
			int height = Screen.height;
			if (height == lastHeight)
			{
				goto IL_036f;
			}
		}
		UpdateViewport();
		bool flag = cameras == null;
		Letterbox16x9 letterbox16x = this;
		if (flag)
		{
			goto IL_0316;
		}
		HashSet<object>.Enumerator enumerator2 = default;
		HashSet<object>.Enumerator enumerator = ((HashSet<object>)(&enumerator2)).GetEnumerator();
		HashSet<object>.Enumerator enumerator3 = default;
		object obj = default;
		UnityEngine.Object obj2;
		while (enumerator3.MoveNext())
		{
			if ((UnityEngine.Object)obj != null)
			{
				bool flag2 = obj == null;
				obj2 = (UnityEngine.Object)obj;
				if (flag2)
				{
					throw new NullReferenceException();
				}
				((Camera)obj).rect = (Rect)(&enumerator2);
			}
		}
		((HashSet<Camera>.Enumerator*)(&enumerator3))->Dispose();
		goto IL_036f;
		IL_036f:
		Scan();
		bool flag3 = frames == null;
		letterbox16x = this;
		if (!flag3)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180C6BDF0");
			Dictionary<object, object>.Enumerator enumerator4 = default;
			while (enumerator4.MoveNext())
			{
				if ((UnityEngine.Object)obj != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
					if ((UnityEngine.Object)obj != null)
					{
						if (obj != null)
						{
							Transform transform = ((Component)obj).transform;
							if ((object)transform != null)
							{
								int childCount = transform.childCount;
								if (childCount > 1)
								{
									Transform canvas = ((Component)obj).transform;
									MoveChildren(canvas, (RectTransform)obj);
								}
								Fit((Canvas)obj, (RectTransform)obj);
								continue;
							}
							throw new NullReferenceException();
						}
						throw new NullReferenceException();
					}
				}
				if (deadCanvases != null)
				{
					deadCanvases.Add((Canvas)obj);
					continue;
				}
				throw new NullReferenceException();
			}
			((Dictionary<Canvas, RectTransform>.Enumerator*)(&enumerator4))->Dispose();
			bool flag4 = deadCanvases == null;
			letterbox16x = (Letterbox16x9)(&enumerator4);
			if (!flag4)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator5 = default;
				while (enumerator5.MoveNext())
				{
					if (frames != null)
					{
						bool flag5 = ((Dictionary<object, object>)(object)frames).Remove(obj);
						continue;
					}
					throw new NullReferenceException();
				}
				((List<Canvas>.Enumerator*)(&enumerator5))->Dispose();
				letterbox16x = (Letterbox16x9)(object)deadCanvases;
				if (deadCanvases != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v214 @ rcx_v46 (Letterbox16x9)+1C]");
					_ = (nint)0 + (nint)1;
					((MonoBehaviour)letterbox16x).m_CancellationTokenSource = null;
					if ((nint)((MonoBehaviour)letterbox16x).m_CancellationTokenSource > 0)
					{
						Array.Clear((Array)(nint)((UnityEngine.Object)letterbox16x).m_CachedPtr, 0, (int)((MonoBehaviour)letterbox16x).m_CancellationTokenSource);
					}
					Predicate<object> match = (Predicate<object>)_003C_003Ec._003C_003E9__14_0;
					bool flag6 = _003C_003Ec._003C_003E9__14_0 != null;
					letterbox16x = (Letterbox16x9)(object)typeof(_003C_003Ec);
					if (!flag6)
					{
						Predicate<Camera> predicate = (_003C_003Ec._003C_003E9__14_0 = (Predicate<object>)((Camera c) => c == null));
						nint num = (nint)typeof(_003C_003Ec);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v902 @ rax_v32 (Il2CppClass<Letterbox16x9+<>c>)+B8]");
						letterbox16x = (Letterbox16x9)((nint)0 + (nint)16);
						match = (Predicate<object>)predicate;
					}
					if (cameras != null)
					{
						int num2 = ((HashSet<object>)(object)cameras).RemoveWhere(match);
						return;
					}
				}
			}
		}
		goto IL_0316;
		IL_0316:
		obj2 = letterbox16x;
		throw new NullReferenceException();
	}

	private unsafe void Scan()
	{
		//IL_001c: Expected Obj, but got I4
		//IL_0025: Expected Obj, but got I4
		//IL_006f: Expected Obj, but got I4
		//IL_0078: Expected Obj, but got I4
		//IL_0046: Unknown result type (might be due to invalid IL or missing references)
		//IL_004b: Expected Obj, but got Unknown
		//IL_01e4: Unknown result type (might be due to invalid IL or missing references)
		//IL_01e9: Expected Obj, but got Unknown
		//IL_01d6: Expected VT, but got Ref
		Canvas[] array = UnityEngine.Object.FindObjectsByType<Canvas>(FindObjectsSortMode.None);
		object obj = 0;
		object obj2 = 0;
		while ((nint)obj2 < array.Length)
		{
			Wrap(array[obj]);
			obj++;
			obj2 = obj;
		}
		Camera[] allCameras = Camera.allCameras;
		object obj3 = 0;
		object obj4 = 0;
		float num = default;
		Rect rect2 = default;
		while ((nint)obj4 < allCameras.Length)
		{
			RenderTexture targetTexture = allCameras[obj3].targetTexture;
			if (targetTexture == null && !((HashSet<object>)(object)cameras).Contains((object)allCameras[obj3]))
			{
				Rect rect = allCameras[obj3].rect;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001803FAEF3h\"");
				if (rect.xMin == 0f)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001803FAEF3h\"");
					if (num == 0f)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001803FAEF3h\"");
						if (num == 1f)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001803FAEF3h\"");
							if (num == 1f)
							{
								bool flag = cameras.Add(allCameras[obj3]);
								allCameras[obj3].rect = (Rect)(&rect2);
							}
						}
					}
				}
			}
			obj3++;
			obj4 = obj3;
		}
	}

	private unsafe void Wrap(Canvas canvas)
	{
		//IL_0285: Expected VT, but got Obj
		//IL_02df: Expected I, but got Obj
		//IL_02f8: Expected Obj, but got I
		//IL_0318: Expected Obj, but got I
		if (!(canvas != null) || !(canvas != barsCanvas))
		{
			return;
		}
		bool flag = (object)canvas == null;
		UnityEngine.Object obj = barsCanvas;
		ref RectTransform reference = ref *(RectTransform*)null;
		UnityEngine.Object obj2 = canvas;
		if (!flag)
		{
			if (canvas.renderMode != RenderMode.ScreenSpaceOverlay)
			{
				return;
			}
			Transform transform = canvas.transform;
			bool flag2 = (object)transform == null;
			obj = null;
			reference = ref *(RectTransform*)null;
			obj2 = canvas;
			if (!flag2)
			{
				Transform parent = transform.parent;
				bool flag3 = parent != null;
				bool flag4 = !flag3;
				obj = null;
				reference = ref *(RectTransform*)null;
				if (flag4)
				{
					goto IL_01dc;
				}
				Transform transform2 = canvas.transform;
				bool flag5 = (object)transform2 == null;
				obj = null;
				reference = ref *(RectTransform*)null;
				obj2 = canvas;
				if (!flag5)
				{
					Transform parent2 = transform2.parent;
					bool flag6 = (object)parent2 == null;
					obj = null;
					reference = ref *(RectTransform*)null;
					obj2 = transform2;
					if (!flag6)
					{
						Canvas componentInParent = parent2.GetComponentInParent<Canvas>(includeInactive: true);
						bool flag7 = componentInParent == null;
						obj = null;
						reference = ref *(RectTransform*)null;
						if (!flag7)
						{
							return;
						}
						goto IL_01dc;
					}
				}
			}
		}
		goto IL_0559;
		IL_01dc:
		bool flag8 = frames == null;
		obj2 = (UnityEngine.Object)(object)frames;
		if (!flag8)
		{
			bool flag9 = ((Dictionary<object, object>)(object)frames).TryGetValue((object)canvas, out object value);
			bool flag10 = !flag9;
			reference = ref *(RectTransform*)(&value);
			if (!flag10)
			{
				bool flag11 = (UnityEngine.Object)value == null;
				reference = ref *(RectTransform*)null;
				if (!flag11)
				{
					return;
				}
			}
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag12 = array == null;
			obj = null;
			obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
			if (!flag12)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v689 @ rdx_v37 (Il2CppClass<System.Type[]>)+40]");
					bool flag13 = ((Dictionary<Canvas, RectTransform>)(object)typeFromHandle).TryGetValue((Canvas)0, out reference);
					bool flag14 = !flag13;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v689 @ rdx_v37 (Il2CppClass<System.Type[]>)+40]");
					obj = (UnityEngine.Object)0;
					obj2 = (UnityEngine.Object)(object)typeFromHandle;
					if (flag14)
					{
						bool flag15 = ((Dictionary<Canvas, RectTransform>)(object)obj2).TryGetValue((Canvas)obj, out reference);
						throw flag15;
					}
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject("Frame16x9", array);
				bool flag16 = (object)gameObject == null;
				obj = (UnityEngine.Object)(object)"Frame16x9";
				reference = ref *(RectTransform*)array;
				obj2 = gameObject;
				if (!flag16)
				{
					RectTransform component = gameObject.GetComponent<RectTransform>();
					Transform parent3 = canvas.transform;
					bool flag17 = (object)component == null;
					obj = null;
					reference = ref *(RectTransform*)array;
					obj2 = canvas;
					if (!flag17)
					{
						component.SetParent(parent3, worldPositionStays: false);
						Vector2 vector = default;
						component.pivot = vector;
						component.anchorMax = vector;
						component.anchorMin = vector;
						Vector2 mouseClickPosition = ((MousePositionDebug)null).GetMouseClickPosition(0.5f);
						component.anchoredPosition = mouseClickPosition;
						GameObject gameObject2 = component.gameObject;
						GameObject gameObject3 = canvas.gameObject;
						bool flag18 = (object)gameObject3 == null;
						obj = null;
						reference = ref *(RectTransform*)null;
						obj2 = canvas;
						if (!flag18)
						{
							int layer = gameObject3.layer;
							bool flag19 = (object)gameObject2 == null;
							obj = null;
							reference = ref *(RectTransform*)null;
							obj2 = gameObject3;
							if (!flag19)
							{
								gameObject2.layer = layer;
								Transform canvas2 = canvas.transform;
								MoveChildren(canvas2, component);
								bool flag20 = frames == null;
								obj = component;
								reference = ref *(RectTransform*)null;
								obj2 = (UnityEngine.Object)(object)frames;
								if (!flag20)
								{
									((Dictionary<object, object>)(object)frames)[(object)canvas] = component;
									Fit(canvas, component);
									return;
								}
							}
						}
					}
				}
			}
		}
		goto IL_0559;
		IL_0559:
		throw new NullReferenceException();
	}

	private unsafe static void MoveChildren(Transform canvas, RectTransform frame)
	{
		//IL_0271: Expected Obj, but got Ref
		//IL_028d: Expected Obj, but got Ref
		//IL_00ef: Expected Obj, but got I4
		//IL_03a5: Expected I, but got Obj
		//IL_00a0: Expected Obj, but got I
		//IL_015f: Expected I, but got Obj
		//IL_016f: Expected Obj, but got I
		//IL_019b: Expected I, but got Obj
		//IL_030b: Expected I, but got Obj
		//IL_0129: Expected Obj, but got I
		//IL_0140: Unknown result type (might be due to invalid IL or missing references)
		//IL_0145: Expected Obj, but got Unknown
		//IL_01c1: Expected Obj, but got I
		//IL_01f6: Expected I, but got Obj
		//IL_00b3: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b8: Expected Obj, but got Unknown
		//IL_023b: Expected I, but got Obj
		//IL_0264: Expected I, but got Obj
		List<Transform> list = new List<Transform>();
		Transform transform = default;
		IEnumerator enumerator = transform.GetEnumerator();
		object obj = default;
		object obj2 = default;
		object obj15 = default;
		UnityEngine.Object obj16 = default;
		object obj20 = default;
		while (true)
		{
			object obj4;
			object obj12;
			if (obj != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				if (obj2 != null)
				{
					bool flag = obj == null;
					transform = null;
					if (flag)
					{
						goto IL_031f;
					}
					object obj3 = obj;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v163 @ r10_v6+12E]");
					if ((nint)0 >= (nint)0)
					{
						goto IL_00dc;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v163 @ r10_v6+B0]");
					obj4 = 0;
					UnityEngine.Object obj5 = null;
					while (true)
					{
						object obj6 = (object)obj5 + (object)obj5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v473 @ r8_v11+v407 @ rax_v47*8]");
						if (0 == (nint)typeof(IEnumerator))
						{
							break;
						}
						obj5 = (UnityEngine.Object)(obj5 + 1);
						UnityEngine.Object obj7 = obj5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v163 @ r10_v6+12E]");
						if ((nint)obj7 < 0)
						{
							continue;
						}
						goto IL_00dc;
					}
					object obj8 = (object)obj5 + (object)obj5;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v473 @ r8_v11+8+v466 @ rcx_v33*8]");
					object obj9 = (nint)0 + (nint)1;
					object obj10 = obj9 << 4;
					object obj11 = obj10 + 312;
					obj12 = obj11 + obj3;
					goto IL_038d;
				}
				object obj13 = (object)(&obj);
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
				object obj14 = (object)(&obj);
				obj14 = obj15;
				if (obj15 != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				break;
			}
			throw new NullReferenceException();
			IL_038d:
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v474 @ rdx_v18] (should have been resolved before IL gen)");
			nint num = (nint)typeof(Transform);
			UnityEngine.Object obj17;
			if ((object)obj16 == null)
			{
				obj17 = null;
				goto IL_0211;
			}
			nint num2 = (nint)obj16;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v493 @ rdx_v20 (Il2CppClass<UnityEngine.Transform>)+130]");
			object obj18 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v376 @ r8_v12 (Il2CppClass<UnityEngine.Object>)+130]");
			nint num3 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v493 @ rdx_v20 (Il2CppClass<UnityEngine.Transform>)+130]");
			bool flag2 = num3 < 0;
			nint num4 = (nint)typeof(Transform);
			Transform transform2 = (Transform)obj16;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v376 @ r8_v12 (Il2CppClass<UnityEngine.Object>)+C8]");
				object obj19 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v527 @ rax_v42+FFFFFFF8+v511 @ rax_v41*8]");
				bool flag3 = 0 != (nint)typeof(Transform);
				obj17 = obj16;
				num4 = (nint)typeof(Transform);
				transform2 = (Transform)obj16;
				if (!flag3)
				{
					goto IL_0211;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_031f;
			IL_00dc:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
			obj4 = 1;
			obj12 = obj20;
			goto IL_038d;
			IL_0211:
			bool flag4 = obj17 != frame;
			bool flag5 = !flag4;
			nint num5 = (nint)typeof(IEnumerator);
			if (!flag5)
			{
				list.Add((Transform)obj17);
				num5 = (nint)typeof(IEnumerator);
			}
			continue;
			IL_031f:
			throw new NullReferenceException();
		}
		List<object>.Enumerator enumerator2 = default;
		Transform transform3 = default;
		while (true)
		{
			if (enumerator2.MoveNext())
			{
				if ((object)transform3 == null)
				{
					break;
				}
				transform3.SetParent(frame, worldPositionStays: false);
				nint num5 = unchecked((nint)null);
				continue;
			}
			((List<Transform>.Enumerator*)(&enumerator2))->Dispose();
			return;
		}
		throw new NullReferenceException();
	}

	private unsafe static void Fit(Canvas canvas, RectTransform frame)
	{
		//IL_01ff: Expected I, but got Obj
		//IL_0052: Expected I, but got Obj
		//IL_0234: Expected I, but got Obj
		//IL_0097: Expected F4, but got VT
		//IL_026e: Invalid comparison between I4 and VT
		//IL_012b: Invalid comparison between I4 and VT
		//IL_0299: Expected I, but got Obj
		//IL_0194: Expected VT, but got Ref
		bool flag = (object)canvas == null;
		UnityEngine.Object obj = frame;
		if (flag)
		{
			goto IL_019a;
		}
		CanvasScaler component = canvas.GetComponent<CanvasScaler>();
		float num2;
		nint num;
		if (component != null)
		{
			bool flag2 = (object)component == null;
			num = unchecked((nint)null);
			obj = null;
			if (flag2)
			{
				goto IL_019a;
			}
			if (component.m_UiScaleMode == CanvasScaler.ScaleMode.ScaleWithScreenSize)
			{
				num2 = (float)component.m_ReferenceResolution;
				goto IL_01ce;
			}
		}
		num2 = 1920f;
		goto IL_01ce;
		IL_019a:
		NullReferenceException ex = new NullReferenceException();
		goto IL_02af;
		IL_01ce:
		float num3 = num2 / 1.7777778f;
		Transform transform = canvas.transform;
		bool flag3 = (object)transform == null;
		num = unchecked((nint)null);
		obj = (UnityEngine.Object)(object)typeof(RectTransform);
		if (flag3)
		{
			goto IL_019a;
		}
		bool flag4 = (object)transform.GetType() != typeof(RectTransform);
		Transform transform2 = null;
		if (!flag4)
		{
			transform2 = transform;
		}
		bool flag5 = (object)transform2 == null;
		Transform transform3 = null;
		num = unchecked((nint)null);
		obj = (UnityEngine.Object)(object)typeof(RectTransform);
		ex = (NullReferenceException)(object)transform;
		if (!flag5)
		{
			bool flag6 = (object)transform.GetType() != typeof(RectTransform);
			transform3 = null;
			if (!flag6)
			{
				transform3 = transform;
			}
			Rect rect = ((RectTransform)transform3).rect;
			Vector2 vector = default;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)0) >= System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref vector) || System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)0) >= System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref vector))
			{
				return;
			}
			float num4 = (float)vector / num2;
			float num5 = (float)vector / num3;
			if (!(num4 > num5))
			{
				bool flag7 = (object)frame == null;
				num = unchecked((nint)null);
				obj = transform3;
				if (flag7)
				{
					goto IL_019a;
				}
			}
			frame.sizeDelta = vector;
			object obj2 = default;
			frame.localScale = (Vector3)(&obj2);
			return;
		}
		goto IL_02af;
		IL_02af:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
	}

	private void UpdateViewport()
	{
		//IL_001c: Expected F4, but got I4
		//IL_0076: Invalid comparison between VT and I4
		//IL_0087: Invalid comparison between VT and I4
		//IL_00b0: Expected Obj, but got I4
		int width = Screen.width;
		lastWidth = width;
		int num = (lastHeight = Screen.height);
		float num3;
		if (num > 0)
		{
			int num2 = lastWidth / num;
			num3 = num2;
		}
		else
		{
			num3 = 1.7777778f;
		}
		Vector2 vector = default;
		if (!(num3 > 1.7777778f))
		{
			viewport = (Rect)vector;
		}
		else
		{
			viewport = (Rect)vector;
		}
		if (barA != null)
		{
			bool flag = viewport < (object)0;
			bool flag2 = viewport == (Rect)(object)0;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			object obj = flag4 & flag3;
			barA.anchorMin = vector;
			if (obj != null)
			{
			}
			barA.anchorMax = vector;
			if (obj != null)
			{
			}
			barB.anchorMin = vector;
			barB.anchorMax = vector;
			barB.offsetMax = vector;
			barB.offsetMin = vector;
			barA.offsetMax = vector;
			barA.offsetMin = vector;
		}
	}

	private void BuildBars()
	{
		//IL_0014: Expected VT, but got Obj
		//IL_003a: Expected VT, but got Obj
		//IL_00cd: Expected VT, but got Obj
		//IL_006d: Expected I, but got Obj
		//IL_007d: Expected Obj, but got I
		//IL_009e: Expected VT, but got Obj
		//IL_015b: Expected VT, but got Obj
		//IL_00fb: Expected I, but got Obj
		//IL_010b: Expected Obj, but got I
		//IL_0212: Expected Obj, but got I4
		//IL_0223: Expected VT, but got Obj
		//IL_0189: Expected I, but got Obj
		//IL_0199: Expected Obj, but got I
		//IL_026d: Expected Obj, but got I4
		//IL_0277: Expected VT, but got Obj
		//IL_02d2: Expected Obj, but got I4
		//IL_02e4: Expected VT, but got Obj
		//IL_0321: Expected Obj, but got I4
		//IL_0330: Expected VT, but got Obj
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v165 @ rdx_v37 (Il2CppClass<System.Type[]>)+40]");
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
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Canvas));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v338 @ rdx_v35 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(GraphicRaycaster));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v418 @ rdx_v33 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj6 = default;
					throw obj6;
				}
			}
			array[2] = typeFromHandle3;
			GameObject gameObject = new GameObject("Bars", array);
			bool flag5 = (object)gameObject == null;
			Type[] array2 = array;
			object obj7 = 0;
			text = "Bars";
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag5)
			{
				Transform transform = gameObject.transform;
				Transform parent = base.transform;
				bool flag6 = (object)transform == null;
				array2 = array;
				obj7 = 0;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)this;
				if (!flag6)
				{
					transform.SetParent(parent, worldPositionStays: false);
					Canvas canvas = (barsCanvas = gameObject.GetComponent<Canvas>());
					bool flag7 = (object)barsCanvas == null;
					array2 = null;
					obj7 = 0;
					text = (string)(object)canvas;
					runtimeTypeHandle = (RuntimeTypeHandle)barsCanvas;
					if (!flag7)
					{
						barsCanvas.renderMode = RenderMode.ScreenSpaceOverlay;
						bool flag8 = (object)barsCanvas == null;
						array2 = null;
						obj7 = 0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)barsCanvas;
						if (!flag8)
						{
							barsCanvas.sortingOrder = 32767;
							Transform parent2 = gameObject.transform;
							RectTransform rectTransform = NewBar("BarA", parent2);
							barA = rectTransform;
							Transform parent3 = gameObject.transform;
							RectTransform rectTransform2 = NewBar("BarB", parent3);
							barB = rectTransform2;
							return;
						}
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private unsafe static RectTransform NewBar(string name, Transform parent)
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
		//IL_0265: Expected I, but got Obj
		//IL_026e: Expected Obj, but got I4
		//IL_0274: Expected Obj, but got I
		//IL_027c: Expected VT, but got Obj
		//IL_0292: Expected I, but got Obj
		//IL_02a2: Expected Obj, but got I
		//IL_02bf: Expected VT, but got Ref
		//IL_03cc: Expected I, but got Obj
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_033a;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v150 @ rdx_v24 (Il2CppClass<System.Type[]>)+40]");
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v324 @ rdx_v22 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Transform transform = default;
					throw transform;
				}
			}
			if (array.Length > 1)
			{
				array[1] = typeFromHandle2;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				nint num3 = (nint)array;
				object obj4 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform2 = gameObject.transform;
					bool flag5 = (object)transform2 == null;
					num3 = (nint)array;
					obj4 = 0;
					text = null;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						transform2.SetParent(parent, worldPositionStays: false);
						Image component = gameObject.GetComponent<Image>();
						bool flag6 = (object)component == null;
						num3 = unchecked((nint)null);
						obj4 = 0;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag6)
						{
							nint num4 = (nint)component;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v390 @ r8_v8 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
							obj4 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v390 @ r8_v8 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
							num3 = 0;
							object obj5 = default;
							component.color = (Color)(&obj5);
							Transform transform3 = gameObject.transform;
							bool flag7 = (object)transform3 != null;
							RectTransform rectTransform = (RectTransform)transform3;
							if (flag7)
							{
								bool flag8 = (object)transform3.GetType() != typeof(RectTransform);
								rectTransform = null;
								if (!flag8)
								{
									rectTransform = (RectTransform)transform3;
								}
								bool flag9 = (object)rectTransform == null;
								nint num5 = (nint)typeof(RectTransform);
								Transform transform4 = transform3;
								if (flag9)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
									goto IL_037f;
								}
							}
							return rectTransform;
						}
					}
				}
				goto IL_033a;
			}
		}
		goto IL_037f;
		IL_037f:
		return (RectTransform)(object)new IndexOutOfRangeException();
		IL_033a:
		throw new NullReferenceException();
	}

	public Letterbox16x9()
	{
		//IL_004e: Expected VT, but got I
		Dictionary<Canvas, RectTransform> dictionary = new Dictionary<Canvas, RectTransform>();
		frames = dictionary;
		cameras = (HashSet<Camera>)(object)new HashSet<object>();
		deadCanvases = new List<Canvas>();
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AC0]");
		viewport = (Rect)0;
	}
}

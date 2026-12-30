using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.UI;

[ExecuteAlways]
[RequireComponent(typeof(Button))]
public class TargetManager : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
{
	public enum LabelSide
	{
		Right = 0,
		Left = 1
	}

	private class StatusDot
	{
		public RectTransform rect;

		public Image image;

		public Color color;

		public bool on;

		public Text word;

		public Coroutine pop;
	}

	[CompilerGenerated]
	private sealed class _003CFadeRoutine_003Ed__63 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public TargetManager _003C_003E4__this;

		public float target;

		private float _003Cstart_003E5__2;

		private float _003Ct_003E5__3;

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
		public _003CFadeRoutine_003Ed__63(int _003C_003E1__state)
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
			//IL_003b: Expected I4, but got I8
			//IL_00e3: Expected I4, but got I8
			//IL_026d: Expected I4, but got Obj
			//IL_01ad: Expected F4, but got I4
			TargetManager targetManager = _003C_003E4__this;
			float num;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null && (object)targetManager.group != null)
				{
					float alpha = targetManager.group.alpha;
					_003Cstart_003E5__2 = alpha;
					_003Ct_003E5__3 = 0f;
					num = _003Ct_003E5__3;
					goto IL_0126;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0259;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3);
				if ((object)_003C_003E4__this != null)
				{
					goto IL_0126;
				}
			}
			goto IL_025f;
			IL_0259:
			return false;
			IL_025f:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0126:
			if (0.12f > num)
			{
				float num2 = _003Ct_003E5__3 / 0.12f;
				if (!(0f > num2))
				{
					if (num2 > 1f)
					{
						num2 = 1f;
					}
				}
				else
				{
					num2 = 0f;
				}
				if ((object)targetManager.group != null)
				{
					float num3 = target - _003Cstart_003E5__2;
					float num4 = num3 * num2;
					float alpha2 = num4 + _003Cstart_003E5__2;
					targetManager.group.alpha = alpha2;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)targetManager.group != null)
			{
				targetManager.group.alpha = target;
				targetManager.fadeRoutine = null;
				goto IL_0259;
			}
			goto IL_025f;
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

	[CompilerGenerated]
	private sealed class _003CPopRoutine_003Ed__52 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public StatusDot dot;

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
		public _003CPopRoutine_003Ed__52(int _003C_003E1__state)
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
			//IL_0031: Expected I4, but got I8
			//IL_003d: Expected F4, but got I4
			//IL_0073: Expected I4, but got I8
			//IL_02f4: Expected I4, but got Obj
			//IL_01ed: Expected VT, but got Ref
			//IL_0106: Expected VT, but got Ref
			//IL_024a: Expected VT, but got Ref
			//IL_0163: Expected VT, but got Ref
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__2 = _003C_003E1__state;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					return false;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
			}
			StatusDot statusDot = dot;
			Vector3 vector = default;
			if (0.45f > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / 0.45f;
				if (dot != null)
				{
					if (0f > num2 || !(num2 > 1f))
					{
					}
					if ((object)statusDot.rect != null)
					{
						statusDot.rect.localScale = (Vector3)(&vector);
						StatusDot statusDot2 = dot;
						if (dot != null && (object)statusDot2.image != null)
						{
							statusDot2.image.color = (Color)(&vector);
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
			}
			else if (dot != null)
			{
				statusDot.pop = null;
				StatusDot statusDot3 = dot;
				if (dot != null && (object)statusDot3.rect != null)
				{
					statusDot3.rect.localScale = (Vector3)(&vector);
					StatusDot statusDot4 = dot;
					if (dot != null && (object)statusDot4.image != null)
					{
						statusDot4.image.color = (Color)(&vector);
						StatusDot statusDot5 = dot;
						if (dot != null && (object)statusDot5.rect != null)
						{
							GameObject gameObject = statusDot5.rect.gameObject;
							if ((object)gameObject != null)
							{
								gameObject.SetActive(value: false);
								return false;
							}
						}
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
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

	[Tooltip("e.g. shoulder, back, waist, butt. Matches the part column in MassageActions.csv and part_{key} in the text CSV")]
	[SerializeField]
	private string partKey;

	[Header("Part Label")]
	[SerializeField]
	private bool showLabel = true;

	[Tooltip("Which way the leader line goes from the target")]
	[SerializeField]
	private LabelSide labelSide;

	[Tooltip("How high the elbow of the leader line is above the target center")]
	[SerializeField]
	private float labelRise = 66f;

	[Tooltip("Horizontal distance from the target center to the elbow")]
	[SerializeField]
	private float labelReach = 64f;

	[Tooltip("Extra horizontal line before the name (pushes the name further out: right for Right, left for Left)")]
	[SerializeField]
	private float nameOffset;

	[SerializeField]
	private int labelFontSize = 30;

	[SerializeField]
	private float lineThickness = 3f;

	[Header("Part State Dot")]
	[Tooltip("Dot next to the name while the part is stiff (PartCondition)")]
	[SerializeField]
	private Color stiffColor;

	[Tooltip("Dot next to the name while the part hurts (PartCondition)")]
	[SerializeField]
	private Color painColor;

	[Header("Spin")]
	[Tooltip("Degrees per second the target circle spins (0 = no spin). The label does not spin")]
	[SerializeField]
	private float spinSpeed;

	[Header("Hover")]
	[Tooltip("Alpha of the target and its label when not hovered (1 when hovered)")]
	[SerializeField]
	private float idleAlpha;

	[SerializeField]
	private Color labelColor;

	private CanvasGroup group;

	private RectTransform ring;

	private Image ringImage;

	private Color ringBaseColor;

	private readonly List<Image> lineImages;

	private Color tintColor;

	private float tintWeight;

	private Color tintTargetColor;

	private float tintTargetWeight;

	private Coroutine fadeRoutine;

	private StatusDot stiffDot;

	private StatusDot painDot;

	private int shownPainSeconds;

	private bool hovering;

	private CanvasGroup labelGroup;

	private readonly List<CanvasGroup> followGroups;

	private const string LabelName = "PartLabel";

	public RectTransform LabelRect
	{
		get
		{
			RectTransform rectTransform;
			if (labelGroup != null)
			{
				if ((object)labelGroup != null)
				{
					Transform transform = labelGroup.transform;
					if ((object)transform == null)
					{
						goto IL_00ba;
					}
					bool flag = (object)transform.GetType() != typeof(RectTransform);
					rectTransform = null;
					if (!flag)
					{
						rectTransform = (RectTransform)transform;
					}
					if ((object)rectTransform != null)
					{
						goto IL_0104;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				}
				return (RectTransform)(object)new NullReferenceException();
			}
			goto IL_00ba;
			IL_00ba:
			rectTransform = null;
			goto IL_0104;
			IL_0104:
			return rectTransform;
		}
	}

	public string PartKey => partKey;

	private void Awake()
	{
		//IL_019c: Expected Obj, but got I4
		//IL_00d9: Expected Obj, but got I4
		//IL_0121: Expected I, but got Obj
		if (!Application.isPlaying)
		{
			return;
		}
		Transform transform = base.transform;
		bool flag = (nint)transform < 0;
		int childCount = transform.childCount;
		int num = childCount - 1;
		if (!flag)
		{
			object obj2;
			do
			{
				Transform transform2 = base.transform;
				Transform child = transform2.GetChild(num);
				GameObject gameObject = child.gameObject;
				string text = gameObject.name;
				bool flag2 = text != "PartLabel";
				bool flag3 = (flag2 ? 1 : 0) < (false ? 1 : 0);
				if (!flag2)
				{
					HideFlags hideFlags = gameObject.hideFlags;
					object obj = hideFlags & HideFlags.DontSave;
					bool flag4 = obj == null;
					flag3 = (nint)obj < 0;
					if (!flag4)
					{
						bool isPlaying = Application.isPlaying;
						nint num2 = (nint)typeof(UnityEngine.Object);
						if (!isPlaying)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v480 @ rcx_v19 (Il2CppClass<UnityEngine.Object>)+E4]");
							flag3 = (nint)0 < (nint)0;
							UnityEngine.Object.DestroyImmediate(gameObject);
						}
						else
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v480 @ rcx_v19 (Il2CppClass<UnityEngine.Object>)+E4]");
							flag3 = (nint)0 < (nint)0;
							UnityEngine.Object.Destroy(gameObject);
						}
					}
				}
				num--;
				obj2 = !flag3;
			}
			while (obj2 != null);
		}
		Button component = GetComponent<Button>();
		UnityAction call = HandleClick;
		component.onClick.AddListener(call);
		CanvasGroup component2 = GetComponent<CanvasGroup>();
		group = component2;
		if (group == null)
		{
			GameObject gameObject2 = base.gameObject;
			CanvasGroup canvasGroup = gameObject2.AddComponent<CanvasGroup>();
			group = canvasGroup;
		}
		group.alpha = idleAlpha;
		BuildRing();
		if (showLabel)
		{
			GameObject label = BuildLabel();
			MoveOutOfMask(label);
		}
		Action<string> value = HandleConditionChanged;
		PartCondition.OnChanged += value;
		Action value2 = HandleLanguageChanged;
		LanguageManager.OnLanguageChanged += value2;
	}

	private void OnDestroy()
	{
		Action<string> value = HandleConditionChanged;
		PartCondition.OnChanged -= value;
		Action value2 = HandleLanguageChanged;
		LanguageManager.OnLanguageChanged -= value2;
		if (labelGroup != null)
		{
			GameObject obj = labelGroup.gameObject;
			UnityEngine.Object.Destroy(obj);
		}
	}

	private void MoveOutOfMask(GameObject label)
	{
		//IL_023f: Expected Obj, but got I4
		//IL_0249: Expected Obj, but got I4
		//IL_0252: Expected Obj, but got I4
		//IL_0264: Expected Obj, but got I4
		//IL_0a8b: Expected I4, but got Obj
		//IL_0349: Unknown result type (might be due to invalid IL or missing references)
		//IL_034e: Expected Obj, but got Unknown
		//IL_058e: Expected VT, but got Obj
		//IL_05ed: Expected I, but got Obj
		//IL_05fd: Expected Obj, but got I
		//IL_0636: Expected Obj, but got I
		//IL_09e1: Expected I4, but got Obj
		bool flag = (object)label == null;
		UnityEngine.Object obj = label;
		UnityEngine.Object obj2 = this;
		RectMask2D componentInParent;
		Transform transform3;
		Transform transform4;
		if (!flag)
		{
			CanvasGroup component = label.GetComponent<CanvasGroup>();
			labelGroup = component;
			componentInParent = GetComponentInParent<RectMask2D>(includeInactive: true);
			if (!(componentInParent != null))
			{
				return;
			}
			bool flag2 = (object)componentInParent == null;
			obj = null;
			obj2 = componentInParent;
			if (!flag2)
			{
				Transform transform = componentInParent.transform;
				bool flag3 = (object)transform == null;
				obj = null;
				obj2 = componentInParent;
				if (!flag3)
				{
					Transform parent = transform.parent;
					if (!(parent != null))
					{
						return;
					}
					Canvas componentInParent2 = GetComponentInParent<Canvas>(includeInactive: true);
					if (componentInParent2 != null)
					{
						bool flag4 = (object)componentInParent2 == null;
						obj = null;
						obj2 = componentInParent2;
						if (!flag4)
						{
							Canvas rootCanvas = componentInParent2.rootCanvas;
							bool flag5 = (object)rootCanvas == null;
							obj = null;
							obj2 = componentInParent2;
							if (!flag5)
							{
								Transform transform2 = rootCanvas.transform;
								transform3 = Letterbox16x9.ContentRoot(transform2);
								obj = null;
								transform4 = transform2;
								goto IL_0208;
							}
						}
					}
					else
					{
						Transform transform5 = componentInParent.transform;
						bool flag6 = (object)transform5 == null;
						obj = null;
						obj2 = componentInParent;
						if (!flag6)
						{
							transform3 = transform5.root;
							obj = null;
							transform4 = transform5;
							goto IL_0208;
						}
					}
				}
			}
		}
		goto IL_0946;
		IL_0946:
		throw new NullReferenceException();
		IL_0208:
		obj2 = transform4;
		if ((object)transform3 != null)
		{
			RectTransform[] componentsInChildren = transform3.GetComponentsInChildren<RectTransform>(includeInactive: true);
			bool flag7 = componentsInChildren == null;
			object obj3 = 0;
			UnityEngine.Object obj4 = (UnityEngine.Object)1;
			object obj5 = 0;
			UnityEngine.Object obj6 = transform3;
			obj = (UnityEngine.Object)1;
			obj2 = transform3;
			if (!flag7)
			{
				Vector2 vector = default;
				while (true)
				{
					RectTransform rectTransform;
					if ((nint)obj5 < componentsInChildren.Length)
					{
						if ((nint)obj3 >= componentsInChildren.Length)
						{
							goto IL_099b;
						}
						rectTransform = componentsInChildren[obj3];
						bool flag8 = (object)componentsInChildren[obj3] == null;
						obj = obj4;
						obj2 = obj6;
						if (flag8)
						{
							break;
						}
						string text = componentsInChildren[obj3].name;
						if (text != "PartLabels")
						{
							obj3++;
							obj4 = (UnityEngine.Object)(object)"PartLabels";
							obj5 = obj3;
							obj6 = (UnityEngine.Object)(object)text;
							continue;
						}
					}
					else
					{
						rectTransform = null;
					}
					IndexOutOfRangeException ex;
					if (rectTransform == null)
					{
						Transform transform6 = componentInParent.transform;
						bool flag9 = (object)transform6 == null;
						obj = null;
						obj2 = componentInParent;
						Transform transform7 = transform6;
						if (flag9)
						{
							break;
						}
						while (true)
						{
							Transform parent2 = transform7.parent;
							if (!(parent2 != null))
							{
								break;
							}
							bool flag10 = (object)transform7 == null;
							obj = null;
							obj2 = parent2;
							if (flag10)
							{
								goto end_IL_027a;
							}
							Transform parent3 = transform7.parent;
							if (!(parent3 != transform3))
							{
								break;
							}
							Transform parent4 = transform7.parent;
							bool flag11 = (object)parent4 == null;
							obj = null;
							obj2 = transform7;
							if (flag11)
							{
								goto end_IL_027a;
							}
							transform7 = parent4;
						}
						Transform transform8 = transform3.Find("Dialogue");
						int siblingIndex2;
						if (transform8 != null)
						{
							bool flag12 = (object)transform8 == null;
							obj = null;
							obj2 = transform8;
							if (flag12)
							{
								break;
							}
							int siblingIndex = transform8.GetSiblingIndex();
							siblingIndex2 = siblingIndex;
						}
						else
						{
							bool flag13 = (object)transform7 == null;
							obj = null;
							obj2 = transform8;
							if (flag13)
							{
								break;
							}
							int siblingIndex3 = transform7.GetSiblingIndex();
							siblingIndex2 = siblingIndex3 + 1;
						}
						Type[] array = new Type[1];
						Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
						bool flag14 = array == null;
						obj = null;
						obj2 = (UnityEngine.Object)(object)typeof(RectTransform);
						if (flag14)
						{
							break;
						}
						bool flag15 = (object)typeFromHandle == null;
						obj4 = null;
						if (!flag15)
						{
							nint num = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ rdx_v59 (Il2CppClass<System.Type[]>)+40]");
							obj4 = (UnityEngine.Object)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ rdx_v59 (Il2CppClass<System.Type[]>)+40]");
							RectTransform[] componentsInChildren2 = ((Component)(object)typeFromHandle).GetComponentsInChildren<RectTransform>(false);
							bool flag16 = componentsInChildren2 == null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1182 @ rdx_v59 (Il2CppClass<System.Type[]>)+40]");
							obj = (UnityEngine.Object)0;
							obj2 = (UnityEngine.Object)(object)typeFromHandle;
							if (flag16)
							{
								RectTransform[] componentsInChildren3 = ((Component)obj2).GetComponentsInChildren<RectTransform>((byte)(int)obj != 0);
								throw componentsInChildren3;
							}
						}
						if (array.Length <= 0)
						{
							goto IL_099b;
						}
						array[0] = typeFromHandle;
						GameObject gameObject = new GameObject("PartLabels", array);
						bool flag17 = (object)gameObject == null;
						obj = (UnityEngine.Object)(object)"PartLabels";
						obj2 = gameObject;
						if (flag17)
						{
							break;
						}
						Transform transform9 = gameObject.transform;
						bool flag18 = (object)transform9 == null;
						obj = (UnityEngine.Object)(object)typeof(RectTransform);
						obj2 = gameObject;
						if (flag18)
						{
							break;
						}
						bool flag19 = (object)transform9.GetType() != typeof(RectTransform);
						rectTransform = null;
						if (!flag19)
						{
							rectTransform = (RectTransform)transform9;
						}
						bool flag20 = (object)rectTransform == null;
						obj4 = (UnityEngine.Object)(object)typeof(RectTransform);
						ex = (IndexOutOfRangeException)(object)transform9;
						if (flag20)
						{
							goto IL_0a7e;
						}
						rectTransform.SetParent(transform3, worldPositionStays: false);
						rectTransform.anchorMin = vector;
						rectTransform.anchorMax = vector;
						rectTransform.offsetMin = vector;
						rectTransform.offsetMax = vector;
						rectTransform.SetSiblingIndex(siblingIndex2);
					}
					Transform parent5 = base.transform;
					while (true)
					{
						if (parent5 != null)
						{
							bool flag21 = (object)rectTransform == null;
							obj = null;
							obj2 = parent5;
							if (flag21)
							{
								break;
							}
							if (!rectTransform.IsChildOf(parent5))
							{
								bool flag22 = (object)parent5 == null;
								obj = parent5;
								obj2 = rectTransform;
								if (flag22)
								{
									break;
								}
								CanvasGroup component2 = parent5.GetComponent<CanvasGroup>();
								if (!(component2 != null))
								{
									goto IL_08c9;
								}
								bool flag23 = followGroups == null;
								obj = null;
								obj2 = (UnityEngine.Object)(object)followGroups;
								if (flag23)
								{
									break;
								}
								followGroups.Add(component2);
								bool flag24 = (object)component2 == null;
								obj = component2;
								obj2 = (UnityEngine.Object)(object)followGroups;
								if (flag24)
								{
									break;
								}
								if (!component2.ignoreParentGroups)
								{
									goto IL_08c9;
								}
							}
						}
						Transform transform10 = label.transform;
						bool flag25 = (object)transform10 == null;
						obj = null;
						obj2 = label;
						if (flag25)
						{
							break;
						}
						transform10.SetParent(rectTransform, worldPositionStays: true);
						bool active = isActiveAndEnabled;
						label.SetActive(active);
						return;
						IL_08c9:
						parent5 = parent5.parent;
					}
					break;
					IL_099b:
					ex = new IndexOutOfRangeException();
					goto IL_0a7e;
					IL_0a7e:
					RectTransform[] componentsInChildren4 = ((Component)(object)ex).GetComponentsInChildren<RectTransform>((byte)(int)obj4 != 0);
					return;
					continue;
					end_IL_027a:
					break;
				}
			}
		}
		goto IL_0946;
	}

	private static Transform FindLayer(Transform root)
	{
		//IL_0020: Expected Obj, but got I4
		//IL_0029: Expected Obj, but got I4
		//IL_00b4: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b9: Expected Obj, but got Unknown
		RectTransform[] componentsInChildren = root.GetComponentsInChildren<RectTransform>(includeInactive: true);
		object obj = 0;
		object obj2 = 0;
		while (true)
		{
			if ((nint)obj < componentsInChildren.Length)
			{
				if ((nint)obj2 >= componentsInChildren.Length)
				{
					break;
				}
				string text = componentsInChildren[obj2].name;
				if (text != "PartLabels")
				{
					obj2++;
					obj = obj2;
					continue;
				}
				return componentsInChildren[obj2];
			}
			return null;
		}
		return (Transform)(object)new IndexOutOfRangeException();
	}

	private unsafe void LateUpdate()
	{
		//IL_0129: Expected VT, but got Ref
		//IL_01ab: Expected VT, but got Ref
		if (!Application.isPlaying || !(labelGroup != null))
		{
			return;
		}
		List<CanvasGroup> list = followGroups;
		if (followGroups != null)
		{
			if (list._size == 0)
			{
				return;
			}
			if ((object)labelGroup != null)
			{
				Transform transform = labelGroup.transform;
				Transform transform2 = base.transform;
				if ((object)transform2 != null)
				{
					Vector3 position = transform2.position;
					if ((object)transform != null)
					{
						float num = default;
						transform.position = (Vector3)(&num);
						Transform transform3 = base.transform;
						if ((object)transform3 != null)
						{
							Vector3 lossyScale = transform3.lossyScale;
							Transform parent = transform.parent;
							if ((object)parent != null)
							{
								Vector3 lossyScale2 = parent.lossyScale;
								transform.localScale = (Vector3)(&num);
								if (followGroups != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
									float num2 = 1f;
									List<object>.Enumerator enumerator = default;
									CanvasGroup canvasGroup = default;
									while (enumerator.MoveNext())
									{
										if ((object)canvasGroup != null)
										{
											float alpha = canvasGroup.alpha;
											num2 *= alpha;
											continue;
										}
										throw new NullReferenceException();
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
									if ((object)labelGroup != null)
									{
										labelGroup.alpha = num2;
										return;
									}
								}
							}
						}
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	private void HandleLanguageChanged()
	{
		RefreshStatus(animate: false);
	}

	private unsafe void Update()
	{
		//IL_0137: Expected VT, but got I4
		//IL_0140: Expected Obj, but got I4
		//IL_016e: Expected VT, but got I4
		//IL_0177: Expected Obj, but got I4
		//IL_009f: Unknown result type (might be due to invalid IL or missing references)
		//IL_00a4: Expected Obj, but got Unknown
		//IL_00dd: Expected F4, but got I4
		//IL_00e6: Expected F4, but got I4
		//IL_02c4: Expected I, but got Obj
		//IL_019c: Expected VT, but got Ref
		//IL_01ac: Expected VT, but got Ref
		//IL_01b5: Expected Obj, but got I4
		//IL_0254: Expected F4, but got I4
		//IL_0286: Expected VT, but got Ref
		if (!Application.isPlaying)
		{
			return;
		}
		if (ring != null)
		{
			bool flag = spinSpeed == 0f;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001805D0C55h\"");
			if (!flag)
			{
				float deltaTime = Time.deltaTime;
				float num = spinSpeed;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
				object obj = num ^ 0;
				float num2 = (float)obj * deltaTime;
				ring.Rotate(0f, 0f, num2);
				float num3 = num2;
				float num4 = 0f;
				float num5 = 0f;
			}
		}
		UpdateTint();
		if (stiffDot == null)
		{
			return;
		}
		StatusDot statusDot = stiffDot;
		bool flag2 = !statusDot.on;
		Vector3 vector = (Vector3)0;
		object obj2 = 0;
		Vector3 vector2 = default;
		if (!flag2)
		{
			bool flag3 = statusDot.pop != null;
			vector = (Vector3)0;
			obj2 = 0;
			if (!flag3)
			{
				nint num6 = (nint)typeof(Vector3);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v501 @ rax_v24 (Il2CppClass<UnityEngine.Vector3>)+B8]");
				nint num7 = 0;
				float time = Time.time;
				float num8 = time * 2.4f;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
				float num9 = num8 * 0.2f;
				float num10 = num9 + 1f;
				float num11 = default;
				float num4 = num11 * num10;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v502 @ rcx_v19 (Il2CppStaticFields<UnityEngine.Vector3>)+14]");
				float num3 = 0f * num10;
				statusDot.rect.localScale = (Vector3)(&vector2);
				float num5 = num11;
				vector = (Vector3)(&vector2);
				obj2 = 0;
			}
		}
		StatusDot statusDot2 = painDot;
		if (statusDot2.on && statusDot2.pop == null)
		{
			float time2 = Time.time;
			float num12 = time2 * 7f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
			bool flag4 = !(0f < num12);
			float num13 = 0f;
			if (!flag4)
			{
				num13 = num12;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B2060");
			StatusDot statusDot3 = painDot;
			statusDot3.rect.localScale = (Vector3)(&vector2);
			if (hovering)
			{
				UpdateWord();
			}
		}
	}

	private void HandleConditionChanged(string part)
	{
		if (part == partKey)
		{
			RefreshStatus(animate: true);
		}
	}

	private void RefreshStatus(bool animate)
	{
		//IL_013d: Expected I4, but got I8
		if (stiffDot == null)
		{
			return;
		}
		bool flag = PartCondition.Instance != null;
		if (flag)
		{
			flag = PartCondition.Instance.IsStiff(partKey);
		}
		SetDot(stiffDot, flag, animate);
		bool flag2 = PartCondition.Instance != null;
		if (flag2)
		{
			flag2 = PartCondition.Instance.IsInPain(partKey);
		}
		SetDot(painDot, flag2, animate);
		Font currentFont = LanguageManager.GetCurrentFont();
		if (currentFont != null)
		{
			StatusDot statusDot = stiffDot;
			statusDot.word.font = currentFont;
			StatusDot statusDot2 = painDot;
			statusDot2.word.font = currentFont;
		}
		shownPainSeconds = -1;
		UpdateWord();
		StatusDot statusDot3 = painDot;
		if (stiffDot != null)
		{
			tintTargetWeight = 1f;
			if (~(statusDot3.on ? 1u : 0u) == 0)
			{
				tintTargetColor = painColor;
			}
			else
			{
				tintTargetColor = stiffColor;
			}
		}
		else
		{
			tintTargetWeight = 0f;
		}
		if (!animate)
		{
			tintWeight = tintTargetWeight;
			tintColor = tintTargetColor;
			ApplyTint();
		}
	}

	private void UpdateTint()
	{
		//IL_0123: Unknown result type (might be due to invalid IL or missing references)
		//IL_0128: Expected Obj, but got Unknown
		//IL_0130: Invalid comparison between F4 and Obj
		//IL_025a: Expected Obj, but got VT
		//IL_026a: Unknown result type (might be due to invalid IL or missing references)
		//IL_026f: Expected Obj, but got Unknown
		//IL_0277: Invalid comparison between F4 and Obj
		//IL_003e: Expected Obj, but got VT
		//IL_004b: Expected Obj, but got VT
		//IL_0058: Expected Obj, but got VT
		//IL_0065: Expected Obj, but got VT
		//IL_00c9: Invalid comparison between F4 and Obj
		//IL_02d5: Expected Obj, but got I
		//IL_02e5: Unknown result type (might be due to invalid IL or missing references)
		//IL_02ea: Expected Obj, but got Unknown
		//IL_02f2: Invalid comparison between F4 and Obj
		//IL_033b: Expected Obj, but got I
		//IL_034b: Unknown result type (might be due to invalid IL or missing references)
		//IL_0350: Expected Obj, but got Unknown
		//IL_0358: Invalid comparison between F4 and Obj
		//IL_01a5: Expected Obj, but got VT
		//IL_01e4: Expected Obj, but got I
		//IL_0223: Expected Obj, but got I
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 00000001805D060Eh\"");
		Color color = default;
		if (tintWeight == tintTargetWeight)
		{
			object obj = tintColor - tintTargetColor;
			object obj2 = color - color;
			object obj3 = color - color;
			object obj4 = color - color;
			object obj5 = obj2 * obj2;
			object obj6 = obj * obj;
			object obj7 = obj3 * obj3;
			object obj8 = obj5 + obj6;
			object obj9 = obj4 * obj4;
			object obj10 = obj8 + obj7;
			object obj11 = obj10 + obj9;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj11))
			{
				return;
			}
		}
		float deltaTime = Time.deltaTime;
		float num = tintTargetWeight;
		float num2 = deltaTime / 0.3f;
		float num3 = tintTargetWeight - tintWeight;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj12 = num3 & 0;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj12))
		{
			float num4 = tintTargetWeight - tintWeight;
			float num5 = ((num4 < 0f) ? (-1f) : 1f);
			float num6 = num5 * num2;
			num = num6 + tintWeight;
		}
		tintWeight = num;
		object obj13 = tintTargetColor - tintColor;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj14 = obj13 & 0;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj14))
		{
			object obj15 = tintTargetColor - tintColor;
			if ((nint)obj15 < 0)
			{
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TargetManager)+C8]");
		nint num7 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TargetManager)+B4]");
		object obj16 = num7 - 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj17 = obj16 & 0;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj17))
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TargetManager)+C8]");
			nint num8 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TargetManager)+B4]");
			object obj18 = num8 - 0;
			if ((nint)obj18 < 0)
			{
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TargetManager)+CC]");
		nint num9 = 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TargetManager)+B8]");
		object obj19 = num9 - 0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj20 = obj19 & 0;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj20))
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TargetManager)+CC]");
			nint num10 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (TargetManager)+B8]");
			object obj21 = num10 - 0;
			if ((nint)obj21 < 0)
			{
				return;
			}
		}
		tintColor = color;
		ApplyTint();
	}

	private unsafe void ApplyTint()
	{
		//IL_0094: Expected Obj, but got I4
		//IL_013b: Expected VT, but got Ref
		//IL_01b1: Expected Obj, but got I4
		//IL_010a: Expected Obj, but got I4
		//IL_0257: Expected F4, but got I4
		//IL_0223: Expected Obj, but got I4
		if (ringImage != null)
		{
			bool flag = 0f < tintWeight;
			float num = 0f - tintWeight;
			bool flag2 = num == 0f;
			bool flag3 = !flag;
			bool flag4 = !flag2;
			object obj = flag4 & flag3;
			if (obj == null)
			{
				bool flag5 = tintWeight < 1f;
				float num2 = tintWeight - 1f;
				bool flag6 = num2 == 0f;
				bool flag7 = !flag5;
				bool flag8 = !flag6;
				object obj2 = flag8 & flag7;
				if (obj2 == null)
				{
				}
			}
			List<object>.Enumerator enumerator = default;
			ringImage.color = (Color)(&enumerator);
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		List<object>.Enumerator enumerator2 = default;
		object obj5 = default;
		while (true)
		{
			if (enumerator2.MoveNext())
			{
				float num3 = tintWeight;
				bool flag9 = 0f < tintWeight;
				float num4 = 0f - tintWeight;
				bool flag10 = num4 == 0f;
				bool flag11 = !flag9;
				bool flag12 = !flag10;
				object obj3 = flag12 & flag11;
				if (obj3 == null)
				{
					bool flag13 = num3 < 1f;
					float num5 = num3 - 1f;
					bool flag14 = num5 == 0f;
					bool flag15 = !flag13;
					bool flag16 = !flag14;
					object obj4 = flag16 & flag15;
					if (obj4 != null)
					{
						num3 = 1f;
					}
				}
				else
				{
					num3 = 0f;
				}
				if (obj5 == null)
				{
					break;
				}
				object obj6 = obj5;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v530 @ r8_v6+2A8] (should have been resolved before IL gen)");
				continue;
			}
			((List<Image>.Enumerator*)(&enumerator2))->Dispose();
			return;
		}
		throw new NullReferenceException();
	}

	private unsafe Color Mix(Color baseColor, float amount)
	{
		//IL_004b: Expected native int or pointer, but got VT
		//IL_005d: Expected native int or pointer, but got VT
		if (0f > amount || amount > 1f)
		{
		}
		Color color = default;
		float r = default;
		((Color*)(nint)color)->r = r;
		((Color*)(nint)color)->a = baseColor.a;
		return color;
	}

	private unsafe void SetDot(StatusDot dot, bool on, bool animate)
	{
		//IL_002d: Expected Obj, but got I4
		//IL_0186: Expected VT, but got Ref
		//IL_019d: Expected VT, but got Ref
		dot.on = on;
		GameObject gameObject3;
		bool active;
		if (!on)
		{
			object obj = animate & dot.on;
			if (obj != null && isActiveAndEnabled)
			{
				GameObject gameObject = dot.word.gameObject;
				gameObject.SetActive(value: false);
				_003CPopRoutine_003Ed__52 obj2 = new _003CPopRoutine_003Ed__52(0);
				obj2._003C_003E1__state = 0;
				obj2.dot = dot;
				Coroutine pop = StartCoroutine(obj2);
				dot.pop = pop;
				return;
			}
			if (dot.pop != null)
			{
				return;
			}
			GameObject gameObject2 = dot.rect.gameObject;
			gameObject2.SetActive(value: false);
			gameObject3 = dot.word.gameObject;
			active = false;
		}
		else
		{
			if (dot.pop != null)
			{
				StopCoroutine(dot.pop);
			}
			dot.pop = null;
			Vector3 vector = default;
			dot.rect.localScale = (Vector3)(&vector);
			dot.image.color = (Color)(&vector);
			gameObject3 = dot.rect.gameObject;
			active = true;
		}
		gameObject3.SetActive(active);
	}

	private unsafe void StopPop(StatusDot dot)
	{
		//IL_0058: Expected VT, but got Ref
		//IL_006f: Expected VT, but got Ref
		if (dot.pop != null)
		{
			StopCoroutine(dot.pop);
		}
		dot.pop = null;
		Vector3 vector = default;
		dot.rect.localScale = (Vector3)(&vector);
		dot.image.color = (Color)(&vector);
	}

	private void UpdateWord()
	{
		//IL_003e: Expected I, but got Obj
		//IL_005d: Expected I, but got Obj
		//IL_006d: Expected Obj, but got I
		//IL_009a: Expected I, but got Obj
		//IL_0477: Expected I, but got Obj
		//IL_0144: Expected I4, but got F8
		//IL_01d4: Expected I, but got Obj
		//IL_0206: Expected Obj, but got I4
		//IL_0262: Expected I, but got Obj
		//IL_0272: Expected Obj, but got I
		//IL_0294: Expected Obj, but got I4
		//IL_02fe: Expected I, but got Obj
		//IL_030e: Expected Obj, but got I
		//IL_0330: Expected Obj, but got I4
		//IL_0396: Expected I, but got Obj
		//IL_03a6: Expected Obj, but got I
		//IL_03c8: Expected Obj, but got I4
		StatusDot statusDot = stiffDot;
		bool flag = stiffDot == null;
		string text = (string)(object)this;
		if (!flag)
		{
			string word = (string)(object)statusDot.word;
			string text2 = LanguageManager.GetText("part_state_stiff");
			bool flag2 = (object)statusDot.word == null;
			nint num = unchecked((nint)null);
			text = "part_state_stiff";
			if (!flag2)
			{
				nint num2 = (nint)word;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v180 @ r8_v8 (Il2CppClass<System.String>)+5F0]");
				object obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v180 @ r8_v8 (Il2CppClass<System.String>)+5E8] (should have been resolved before IL gen)");
				StatusDot statusDot2 = painDot;
				bool flag3 = painDot == null;
				num = (nint)text2;
				text = (string)(object)statusDot.word;
				if (!flag3)
				{
					if (statusDot2.on)
					{
						bool flag4 = (object)PartCondition.Instance == null;
						num = (nint)text2;
						text = (string)(object)PartCondition.Instance;
						if (flag4)
						{
							goto IL_041e;
						}
						float painRemaining = PartCondition.Instance.GetPainRemaining(partKey);
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtss2sd xmm0,xmm6\"");
						double num3 = Math.Ceiling(0.0);
						if (num3 != (double)shownPainSeconds)
						{
							StatusDot statusDot3 = painDot;
							shownPainSeconds = (int)num3;
							int fontSize = statusDot3.word.fontSize;
							float num4 = (float)fontSize * 0.75f;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
							StatusDot statusDot4 = painDot;
							object[] array = new object[4];
							string text3 = LanguageManager.GetText("part_state_pain");
							if (text3 != null)
							{
								nint num5 = (nint)array;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v667 @ rdx_v46 (Il2CppClass<System.Object[]>)+40]");
								num = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj2 = default;
								bool flag5 = obj2 == null;
								obj = 0;
								text = text3;
								if (flag5)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj3 = default;
									throw obj3;
								}
							}
							array[0] = text3;
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object obj4 = default;
							if (obj4 != null)
							{
								nint num6 = (nint)array;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v695 @ rdx_v44 (Il2CppClass<System.Object[]>)+40]");
								object obj5 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj6 = default;
								bool flag6 = obj6 == null;
								obj = 0;
								object obj7 = obj4;
								if (flag6)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj8 = default;
									throw obj8;
								}
							}
							array[1] = obj4;
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul esi\"");
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object obj9 = default;
							if (obj9 != null)
							{
								nint num7 = (nint)array;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v729 @ rdx_v42 (Il2CppClass<System.Object[]>)+40]");
								object obj10 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj11 = default;
								bool flag7 = obj11 == null;
								obj = 0;
								object obj12 = obj9;
								if (flag7)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj13 = default;
									throw obj13;
								}
							}
							array[2] = obj9;
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"imul esi\"");
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							object obj14 = default;
							if (obj14 != null)
							{
								nint num8 = (nint)array;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v765 @ rdx_v40 (Il2CppClass<System.Object[]>)+40]");
								object obj15 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj16 = default;
								bool flag8 = obj16 == null;
								obj = 0;
								object obj17 = obj14;
								if (flag8)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									object obj18 = default;
									throw obj18;
								}
							}
							array[3] = obj14;
							string text4 = string.Format("{0} <size={1}>[{2}:{3:00}]</size>", array);
							statusDot4.word.text = text4;
						}
					}
					ShowWords();
					return;
				}
			}
		}
		goto IL_041e;
		IL_041e:
		throw new NullReferenceException();
	}

	private void ShowWords()
	{
		StatusDot statusDot = stiffDot;
		GameObject gameObject = statusDot.word.gameObject;
		bool flag;
		if (!hovering)
		{
			flag = false;
		}
		else
		{
			StatusDot statusDot2 = stiffDot;
			flag = statusDot2.on;
		}
		bool flag2 = !flag;
		bool active = !flag2;
		gameObject.SetActive(active);
		StatusDot statusDot3 = painDot;
		GameObject gameObject2 = statusDot3.word.gameObject;
		bool flag3 = !hovering;
		bool flag4 = false;
		if (!flag3)
		{
			StatusDot statusDot4 = painDot;
			flag4 = statusDot4.on;
		}
		bool flag5 = !flag4;
		bool active2 = !flag5;
		gameObject2.SetActive(active2);
	}

	[IteratorStateMachine(typeof(_003CPopRoutine_003Ed__52))]
	private IEnumerator PopRoutine(StatusDot dot)
	{
		_003CPopRoutine_003Ed__52 obj = new _003CPopRoutine_003Ed__52(0);
		obj._003C_003E1__state = 0;
		obj.dot = dot;
		return obj;
	}

	private unsafe void BuildRing()
	{
		//IL_0043: Expected VT, but got Obj
		//IL_006e: Expected VT, but got Obj
		//IL_0106: Expected VT, but got Obj
		//IL_00a1: Expected I, but got Obj
		//IL_00b1: Expected Obj, but got I
		//IL_00d7: Expected VT, but got Obj
		//IL_01ba: Expected Obj, but got I4
		//IL_01d3: Expected VT, but got Obj
		//IL_0134: Expected I, but got Obj
		//IL_0144: Expected Obj, but got I
		//IL_05bf: Expected Obj, but got I4
		//IL_02c5: Expected Obj, but got I4
		//IL_02dd: Expected VT, but got Obj
		//IL_05f3: Expected Obj, but got I4
		//IL_060f: Expected I, but got Obj
		//IL_0309: Expected VT, but got Obj
		//IL_062b: Expected I, but got Obj
		//IL_064b: Expected Obj, but got I
		//IL_0665: Expected Obj, but got I4
		//IL_066d: Expected Obj, but got I
		//IL_0327: Expected VT, but got Obj
		//IL_068e: Expected I, but got Obj
		//IL_06ae: Expected Obj, but got I
		//IL_06d0: Expected Obj, but got I4
		//IL_06d8: Expected Obj, but got I
		//IL_0345: Expected VT, but got Obj
		//IL_06f9: Expected I, but got Obj
		//IL_0719: Expected Obj, but got I
		//IL_073b: Expected Obj, but got I4
		//IL_0743: Expected Obj, but got I
		//IL_0363: Expected VT, but got Obj
		//IL_0764: Expected I, but got Obj
		//IL_0784: Expected Obj, but got I
		//IL_07a6: Expected Obj, but got I4
		//IL_07ae: Expected Obj, but got I
		//IL_038f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0394: Expected VT, but got Unknown
		//IL_03be: Expected Obj, but got I4
		//IL_03e1: Expected I, but got Obj
		//IL_03f1: Expected Obj, but got I
		//IL_0401: Expected Obj, but got I
		//IL_041b: Expected VT, but got F4
		//IL_042a: Expected VT, but got F4
		//IL_0449: Expected VT, but got Ref
		//IL_04ad: Expected VT, but got Ref
		//IL_04c3: Expected I, but got Obj
		//IL_04d3: Expected VT, but got I
		//IL_04e3: Expected Obj, but got I
		//IL_04f0: Expected VT, but got Ref
		//IL_0514: Expected Obj, but got I
		//IL_0519: Expected VT, but got Obj
		Image component = GetComponent<Image>();
		if (!(component != null))
		{
			return;
		}
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		Type[] array2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		GameObject gameObject;
		object obj4;
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v418 @ rdx_v51 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				array2 = null;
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
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v542 @ rdx_v49 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				array2 = null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					IntPtr intPtr = default;
					throw intPtr;
				}
			}
			array[1] = typeFromHandle2;
			gameObject = new GameObject("Ring", array);
			bool flag4 = (object)gameObject == null;
			obj4 = 0;
			text = "Ring";
			array2 = array;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag4)
			{
				Transform transform = gameObject.transform;
				if ((object)transform == null)
				{
					ring = null;
					goto IL_029c;
				}
				bool flag5 = (object)transform.GetType() != typeof(RectTransform);
				Transform transform2 = null;
				if (!flag5)
				{
					transform2 = transform;
				}
				bool flag6 = (object)transform2 == null;
				obj4 = 0;
				array2 = (Type[])(object)typeof(RectTransform);
				if (!flag6)
				{
					ring = (RectTransform)transform2;
					bool flag7 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform3 = null;
					if (!flag7)
					{
						transform3 = transform;
					}
					bool flag8 = (object)transform3 == null;
					obj4 = 0;
					array2 = (Type[])(object)typeof(RectTransform);
					nint num3 = (nint)typeof(RectTransform);
					if (!flag8)
					{
						goto IL_029c;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				throw new IndexOutOfRangeException();
			}
		}
		goto IL_0539;
		IL_029c:
		Transform parent = base.transform;
		bool flag9 = (object)ring == null;
		obj4 = 0;
		text = null;
		array2 = (Type[])(object)typeof(RectTransform);
		runtimeTypeHandle = (RuntimeTypeHandle)this;
		if (!flag9)
		{
			ring.SetParent(parent, worldPositionStays: false);
			runtimeTypeHandle = (RuntimeTypeHandle)ring;
			nint num4 = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v307 @ rax_v35 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num5 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v287 @ rdx_v27 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
			object obj5 = 0;
			bool flag10 = (object)ring == null;
			obj4 = 0;
			text = (string)num5;
			array2 = null;
			if (!flag10)
			{
				Vector2 vector = default;
				ring.anchorMin = vector;
				runtimeTypeHandle = (RuntimeTypeHandle)ring;
				nint num6 = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v308 @ rax_v38 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				nint num7 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ rdx_v29 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
				obj5 = 0;
				bool flag11 = (object)ring == null;
				Vector2 vector2 = vector;
				obj4 = 0;
				text = (string)num7;
				array2 = null;
				if (!flag11)
				{
					ring.anchorMax = vector;
					runtimeTypeHandle = (RuntimeTypeHandle)ring;
					nint num8 = (nint)typeof(Vector2);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v309 @ rax_v41 (Il2CppClass<UnityEngine.Vector2>)+B8]");
					nint num9 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v289 @ rdx_v31 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
					obj5 = 0;
					bool flag12 = (object)ring == null;
					vector2 = vector;
					obj4 = 0;
					text = (string)num9;
					array2 = null;
					if (!flag12)
					{
						ring.offsetMin = vector;
						runtimeTypeHandle = (RuntimeTypeHandle)ring;
						nint num10 = (nint)typeof(Vector2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v310 @ rax_v44 (Il2CppClass<UnityEngine.Vector2>)+B8]");
						nint num11 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v290 @ rdx_v33 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
						obj5 = 0;
						bool flag13 = (object)ring == null;
						vector2 = vector;
						obj4 = 0;
						text = (string)num11;
						array2 = null;
						if (!flag13)
						{
							ring.offsetMax = vector;
							Image component2 = gameObject.GetComponent<Image>();
							runtimeTypeHandle = (RuntimeTypeHandle)(this + 144);
							ringImage = component2;
							bool flag14 = (object)component == null;
							vector2 = vector;
							obj4 = 0;
							text = (string)(object)component2;
							array2 = null;
							if (!flag14)
							{
								nint num12 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v786 @ r8_v16 (Il2CppClass<UnityEngine.UI.Image>)+298]");
								obj4 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v786 @ r8_v16 (Il2CppClass<UnityEngine.UI.Image>)+2A0]");
								array2 = (Type[])0;
								Color color = component.color;
								vector2 = (Vector2)color.r;
								ringBaseColor = (Color)color.r;
								bool flag15 = (object)component2 == null;
								text = (string)(object)component;
								float num13 = default;
								runtimeTypeHandle = (RuntimeTypeHandle)(&num13);
								if (!flag15)
								{
									component2.sprite = component.sprite;
									component2.type = component.m_Type;
									component2.preserveAspect = component.m_PreserveAspect;
									Color color2 = component.color;
									component2.color = (Color)(&num13);
									component2.raycastTarget = false;
									nint num14 = (nint)component;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
									vector2 = (Vector2)0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v816 @ r8_v27 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
									array2 = (Type[])0;
									component.color = (Color)(&num13);
									Button component3 = GetComponent<Button>();
									bool flag16 = (object)component3 == null;
									text = (string)0;
									runtimeTypeHandle = (RuntimeTypeHandle)this;
									if (!flag16)
									{
										component3.targetGraphic = component2;
										return;
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_0539;
		IL_0539:
		throw new NullReferenceException();
	}

	private void HandleClick()
	{
		ActionListPanel.Instance.ShowPart(partKey);
	}

	public void OnPointerEnter(PointerEventData eventData)
	{
		SetHover(hover: true);
	}

	public void OnPointerExit(PointerEventData eventData)
	{
		SetHover(hover: false);
	}

	private void SetHover(bool hover)
	{
		hovering = hover;
		float target = ((!hover) ? idleAlpha : 1f);
		if (isActiveAndEnabled)
		{
			if (fadeRoutine != null)
			{
				StopCoroutine(fadeRoutine);
			}
			_003CFadeRoutine_003Ed__63 obj = new _003CFadeRoutine_003Ed__63(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = target;
			Coroutine coroutine = StartCoroutine(obj);
			fadeRoutine = coroutine;
		}
		if (stiffDot != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 102 Invalid \"Jump target not found in method: 0x1805D03E0\"");
		}
	}

	private unsafe void OnDisable()
	{
		//IL_00b2: Expected Obj, but got I4
		//IL_00da: Expected Obj, but got I4
		//IL_019d: Expected Obj, but got I
		//IL_0321: Unknown result type (might be due to invalid IL or missing references)
		//IL_0326: Expected Obj, but got Unknown
		//IL_026f: Expected VT, but got Ref
		//IL_026f: Expected Obj, but got I
		//IL_027f: Expected Obj, but got I
		//IL_02ac: Expected Obj, but got I
		//IL_02d9: Expected Obj, but got I
		//IL_0300: Expected Obj, but got I
		//IL_0313: Expected Obj, but got I4
		if (labelGroup != null)
		{
			List<CanvasGroup> list = followGroups;
			if (list._size > 0)
			{
				GameObject gameObject = labelGroup.gameObject;
				gameObject.SetActive(value: false);
			}
		}
		bool flag = group != null;
		bool flag2 = !flag;
		object obj = 0;
		if (!flag2)
		{
			group.alpha = idleAlpha;
			obj = 0;
		}
		fadeRoutine = null;
		hovering = false;
		StatusDot[] array = new StatusDot[2];
		if (stiffDot != null)
		{
			object obj2 = array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj3 = default;
			if (obj3 == null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				StatusDot statusDot = default;
				throw statusDot;
			}
		}
		array[0] = stiffDot;
		if (painDot != null)
		{
			object obj4 = array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v507 @ rdx_v23+40]");
			object obj5 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj6 = default;
			bool flag3 = obj6 == null;
			StatusDot statusDot2 = painDot;
			if (flag3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				object obj7 = default;
				throw obj7;
			}
		}
		array[1] = painDot;
		Coroutine coroutine = null;
		Coroutine coroutine2 = null;
		Vector3 oneVector = default;
		while ((nint)coroutine2 < array.Length)
		{
			object obj8 = array[(object)coroutine];
			if (array[(object)coroutine] != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rbx_v8+40]");
				if ((nint)0 != 0)
				{
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rbx_v8+10]");
					((Transform)0).localScale = (Vector3)(&oneVector);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rbx_v8+18]");
					object obj9 = 0;
					object obj10 = obj9;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v618 @ r8_v10+2A8] (should have been resolved before IL gen)");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rbx_v8+10]");
					GameObject gameObject2 = ((Component)0).gameObject;
					gameObject2.SetActive(value: false);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rbx_v8+38]");
					GameObject gameObject3 = ((Component)0).gameObject;
					gameObject3.SetActive(value: false);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rbx_v8+20]");
					object obj11 = 0;
					oneVector = Vector3.one;
					obj = 0;
				}
			}
			coroutine = (Coroutine)(coroutine + 1);
			coroutine2 = coroutine;
		}
	}

	private void OnEnable()
	{
		if (labelGroup != null)
		{
			List<CanvasGroup> list = followGroups;
			if (list._size > 0)
			{
				GameObject gameObject = labelGroup.gameObject;
				gameObject.SetActive(value: true);
				LateUpdate();
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 117 Invalid \"Jump target not found in method: 0x1805CFCC0\"");
		throw new NullReferenceException();
	}

	private void OnEnablePlaying()
	{
		if (labelGroup != null)
		{
			List<CanvasGroup> list = followGroups;
			if (list._size > 0)
			{
				GameObject gameObject = labelGroup.gameObject;
				gameObject.SetActive(value: true);
				LateUpdate();
			}
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 117 Invalid \"Jump target not found in method: 0x1805CFCC0\"");
		throw new NullReferenceException();
	}

	private void RemovePreviewLabels()
	{
		//IL_0175: Expected Obj, but got I4
		//IL_00b2: Expected Obj, but got I4
		//IL_00fa: Expected I, but got Obj
		Transform transform = base.transform;
		bool flag = (nint)transform < 0;
		int childCount = transform.childCount;
		int num = childCount - 1;
		if (flag)
		{
			return;
		}
		object obj2;
		do
		{
			Transform transform2 = base.transform;
			Transform child = transform2.GetChild(num);
			GameObject gameObject = child.gameObject;
			string text = gameObject.name;
			bool flag2 = text != "PartLabel";
			bool flag3 = (flag2 ? 1 : 0) < (false ? 1 : 0);
			if (!flag2)
			{
				HideFlags hideFlags = gameObject.hideFlags;
				object obj = hideFlags & HideFlags.DontSave;
				bool flag4 = obj == null;
				flag3 = (nint)obj < 0;
				if (!flag4)
				{
					bool isPlaying = Application.isPlaying;
					nint num2 = (nint)typeof(UnityEngine.Object);
					if (!isPlaying)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v256 @ rcx_v15 (Il2CppClass<UnityEngine.Object>)+E4]");
						flag3 = (nint)0 < (nint)0;
						UnityEngine.Object.DestroyImmediate(gameObject);
					}
					else
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v256 @ rcx_v15 (Il2CppClass<UnityEngine.Object>)+E4]");
						flag3 = (nint)0 < (nint)0;
						UnityEngine.Object.Destroy(gameObject);
					}
				}
			}
			num--;
			obj2 = !flag3;
		}
		while (obj2 != null);
	}

	private void Fade(float target)
	{
		if (isActiveAndEnabled)
		{
			if (fadeRoutine != null)
			{
				StopCoroutine(fadeRoutine);
			}
			_003CFadeRoutine_003Ed__63 obj = new _003CFadeRoutine_003Ed__63(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = target;
			Coroutine coroutine = StartCoroutine(obj);
			fadeRoutine = coroutine;
		}
	}

	[IteratorStateMachine(typeof(_003CFadeRoutine_003Ed__63))]
	private IEnumerator FadeRoutine(float target)
	{
		_003CFadeRoutine_003Ed__63 obj = new _003CFadeRoutine_003Ed__63(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.target = target;
		return obj;
	}

	private unsafe GameObject BuildLabel()
	{
		//IL_0030: Expected VT, but got Obj
		//IL_009c: Expected I, but got Obj
		//IL_00ac: Expected Obj, but got I
		//IL_00dd: Expected Obj, but got I
		//IL_0136: Expected VT, but got Obj
		//IL_0177: Expected I, but got Obj
		//IL_0187: Expected Obj, but got I
		//IL_01b8: Expected Obj, but got I
		//IL_1679: Expected I, but got Obj
		//IL_02fe: Expected VT, but got F4
		//IL_030b: Expected VT, but got F4
		//IL_1694: Expected VT, but got F4
		//IL_16a7: Expected I, but got Obj
		//IL_16c7: Expected F4, but got I
		//IL_16d4: Expected VT, but got F4
		//IL_16f8: Expected VT, but got F4
		//IL_170c: Expected Obj, but got I
		//IL_1730: Expected I, but got Obj
		//IL_17a4: Expected VT, but got F4
		//IL_0348: Expected VT, but got F4
		//IL_0355: Expected VT, but got F4
		//IL_17df: Expected I, but got Obj
		//IL_03f3: Expected VT, but got F4
		//IL_040b: Expected VT, but got Ref
		//IL_041c: Expected VT, but got Ref
		//IL_043e: Expected VT, but got Obj
		//IL_045e: Expected VT, but got F4
		//IL_0473: Expected VT, but got F4
		//IL_0578: Expected VT, but got F4
		//IL_058d: Expected VT, but got F4
		//IL_04da: Expected I, but got Obj
		//IL_04ea: Expected Obj, but got I
		//IL_0513: Expected VT, but got F4
		//IL_0528: Expected VT, but got F4
		//IL_0546: Expected Obj, but got I
		//IL_05ca: Expected VT, but got Obj
		//IL_06a9: Expected VT, but got F4
		//IL_06be: Expected VT, but got F4
		//IL_060b: Expected I, but got Obj
		//IL_061b: Expected Obj, but got I
		//IL_0644: Expected VT, but got F4
		//IL_0659: Expected VT, but got F4
		//IL_0677: Expected Obj, but got I
		//IL_06fb: Expected VT, but got Obj
		//IL_07da: Expected VT, but got F4
		//IL_07ef: Expected VT, but got F4
		//IL_073c: Expected I, but got Obj
		//IL_074c: Expected Obj, but got I
		//IL_0775: Expected VT, but got F4
		//IL_078a: Expected VT, but got F4
		//IL_07a8: Expected Obj, but got I
		//IL_084c: Expected VT, but got F4
		//IL_0861: Expected VT, but got F4
		//IL_08b5: Expected VT, but got F4
		//IL_08ca: Expected VT, but got F4
		//IL_1861: Expected VT, but got F4
		//IL_1876: Expected VT, but got F4
		//IL_1895: Expected I, but got Obj
		//IL_095a: Expected VT, but got F4
		//IL_096c: Expected VT, but got F4
		//IL_18b0: Expected VT, but got F4
		//IL_18bd: Expected VT, but got F4
		//IL_09b1: Expected VT, but got F4
		//IL_18e2: Unknown result type (might be due to invalid IL or missing references)
		//IL_18e7: Expected I4, but got Unknown
		//IL_09c8: Expected VT, but got I4
		//IL_193a: Expected VT, but got F4
		//IL_194a: Expected Obj, but got I4
		//IL_195b: Expected Obj, but got I4
		//IL_0a92: Expected VT, but got F4
		//IL_0aaf: Expected Obj, but got I
		//IL_0b10: Expected VT, but got F4
		//IL_0b6a: Expected VT, but got F4
		//IL_0bc4: Expected VT, but got F4
		//IL_0be5: Expected Obj, but got I
		//IL_0c03: Expected I, but got Obj
		//IL_0c2e: Expected VT, but got F4
		//IL_0c3b: Expected VT, but got F4
		//IL_0c4d: Expected VT, but got F4
		//IL_197e: Expected VT, but got F4
		//IL_1995: Expected VT, but got F4
		//IL_0c66: Expected VT, but got Obj
		//IL_0c81: Expected VT, but got F4
		//IL_0c89: Expected VT, but got F4
		//IL_0d6f: Expected VT, but got F4
		//IL_0d77: Expected VT, but got F4
		//IL_0ce7: Expected I, but got Obj
		//IL_0cf7: Expected Obj, but got I
		//IL_0d20: Expected VT, but got F4
		//IL_0d28: Expected VT, but got F4
		//IL_0d3d: Expected Obj, but got I
		//IL_0dab: Expected VT, but got Obj
		//IL_0e74: Expected VT, but got F4
		//IL_0e7c: Expected VT, but got F4
		//IL_0dec: Expected I, but got Obj
		//IL_0dfc: Expected Obj, but got I
		//IL_0e25: Expected VT, but got F4
		//IL_0e2d: Expected VT, but got F4
		//IL_0e42: Expected Obj, but got I
		//IL_0ed0: Expected VT, but got F4
		//IL_0ed8: Expected VT, but got F4
		//IL_0f2c: Expected VT, but got F4
		//IL_0f34: Expected VT, but got F4
		//IL_0fa9: Expected VT, but got F4
		//IL_0fb1: Expected VT, but got F4
		//IL_0fc5: Expected Obj, but got I
		//IL_1014: Expected VT, but got Ref
		//IL_103d: Expected I, but got Obj
		//IL_104d: Expected Obj, but got I
		//IL_1a10: Expected VT, but got F4
		//IL_1a1f: Expected Obj, but got I
		//IL_106e: Expected VT, but got Ref
		//IL_107b: Expected VT, but got F4
		//IL_1162: Expected VT, but got F4
		//IL_1173: Expected VT, but got F4
		//IL_1a49: Expected VT, but got Ref
		//IL_1a74: Expected VT, but got Ref
		//IL_11e3: Unknown result type (might be due to invalid IL or missing references)
		//IL_11e8: Expected Obj, but got Unknown
		//IL_1236: Expected VT, but got F4
		//IL_128f: Expected VT, but got F4
		//IL_12e8: Expected VT, but got F4
		//IL_1341: Expected VT, but got F4
		//IL_138a: Expected VT, but got F4
		//IL_13b6: Expected Obj, but got I
		//IL_13d2: Expected Obj, but got I
		//IL_13f5: Expected VT, but got F4
		//IL_1432: Expected Obj, but got I
		//IL_1451: Expected VT, but got F4
		//IL_148f: Expected Obj, but got I
		//IL_14aa: Expected VT, but got F4
		//IL_1503: Expected VT, but got F4
		//IL_154c: Expected VT, but got F4
		//IL_1578: Expected Obj, but got I
		//IL_1594: Expected Obj, but got I
		float num = ((labelSide != LabelSide.Right) ? (-1f) : 1f);
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		Component typeFromHandle2 = (Component)(object)typeof(RectTransform);
		GameObject gameObject;
		if (!flag)
		{
			bool flag2 = (object)typeFromHandle == null;
			string text2 = null;
			Type typeFromHandle3 = typeof(RectTransform);
			if (!flag2)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v678 @ rdx_v139 (Il2CppClass<System.Type[]>)+40]");
				text2 = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag3 = obj == null;
				typeFromHandle3 = typeFromHandle;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v678 @ rdx_v139 (Il2CppClass<System.Type[]>)+40]");
				string text3 = (string)0;
				Type type = typeFromHandle;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type2 = default;
					throw type2;
				}
			}
			if (array.Length > 0)
			{
				array[0] = typeFromHandle;
				Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
				bool flag4 = (object)typeFromHandle4 == null;
				text2 = null;
				typeFromHandle3 = typeof(CanvasGroup);
				if (!flag4)
				{
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v974 @ rdx_v137 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj2 = default;
					bool flag5 = obj2 == null;
					typeFromHandle3 = typeFromHandle4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v974 @ rdx_v137 (Il2CppClass<System.Type[]>)+40]");
					string text4 = (string)0;
					Type type3 = typeFromHandle4;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj3 = default;
						throw obj3;
					}
				}
				if (array.Length > 1)
				{
					array[1] = typeFromHandle4;
					gameObject = new GameObject("PartLabel", array);
					bool flag6 = (object)gameObject == null;
					Type[] array2 = array;
					int num4 = 0;
					text = "PartLabel";
					typeFromHandle2 = (Component)(object)gameObject;
					if (!flag6)
					{
						Transform transform = gameObject.transform;
						bool flag7 = (object)transform == null;
						array2 = array;
						num4 = 0;
						if (!flag7)
						{
							bool flag8 = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag8)
							{
								transform2 = transform;
							}
							bool flag9 = (object)transform2 == null;
							array2 = array;
							num4 = 0;
							nint num5 = (nint)typeof(RectTransform);
							if (flag9)
							{
								goto IL_1a7d;
							}
							Transform parent = base.transform;
							transform2.SetParent(parent, worldPositionStays: false);
							float num6 = default;
							((RectTransform)transform2).anchorMax = (Vector2)num6;
							((RectTransform)transform2).anchorMin = (Vector2)num6;
							((RectTransform)transform2).sizeDelta = (Vector2)num6;
							nint num7 = (nint)typeof(Vector2);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1608 @ rax_v52 (Il2CppClass<UnityEngine.Vector2>)+B8]");
							nint num8 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1609 @ rcx_v43 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
							float num9 = 0f;
							((RectTransform)transform2).anchoredPosition = (Vector2)num6;
							CanvasGroup component = gameObject.GetComponent<CanvasGroup>();
							bool flag10 = (object)component == null;
							Vector2 vector = (Vector2)num6;
							array2 = null;
							num4 = 0;
							text = (string)0;
							typeFromHandle2 = (Component)(object)gameObject;
							if (!flag10)
							{
								component.blocksRaycasts = false;
								component.interactable = false;
								nint num10 = (nint)typeof(Vector2);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1634 @ rax_v58 (Il2CppClass<UnityEngine.Vector2>)+B8]");
								nint num11 = 0;
								float num12 = num * labelReach;
								float num13 = labelRise;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1635 @ rcx_v49 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
								float num14 = num13 - 0f;
								float num15 = num12 - (float)Vector2.zero;
								RectTransform rectTransform = CreateLine((RectTransform)transform2, "Slant");
								bool flag11 = (object)rectTransform == null;
								vector = (Vector2)num6;
								array2 = (Type[])(object)"Slant";
								num4 = 0;
								text = (string)(object)transform2;
								typeFromHandle2 = this;
								if (!flag11)
								{
									rectTransform.pivot = (Vector2)num6;
									rectTransform.anchoredPosition = (Vector2)num6;
									nint num16 = (nint)typeof(Math);
									float num17 = num15 * num15;
									float num18 = num14 * num14;
									float num19 = num17 + num18;
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"ucomisd xmm0,xmm2\"");
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1675 @ rcx_v54 (Il2CppClass<System.Math>)+E4]");
									if ((nint)0 <= (nint)0)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtpd xmm0,xmm2\"");
									}
									else
									{
										double num20 = Math.Sqrt(num19);
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvtsd2ss xmm2,xmm0\"");
									rectTransform.sizeDelta = (Vector2)num6;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3778");
									float num21 = default;
									Quaternion quaternion = Quaternion.Euler((Vector3)(&num21));
									rectTransform.localRotation = (Quaternion)(&num21);
									Type[] array3 = new Type[3];
									Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
									bool flag12 = array3 == null;
									Vector2 vector2 = (Vector2)num6;
									num9 = num6;
									vector = (Vector2)quaternion.x;
									array2 = null;
									num4 = 0;
									text = null;
									typeFromHandle2 = (Component)(object)typeof(RectTransform);
									if (!flag12)
									{
										bool flag13 = (object)typeFromHandle5 == null;
										text2 = null;
										typeFromHandle3 = typeof(RectTransform);
										if (!flag13)
										{
											nint num22 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1742 @ rdx_v135 (Il2CppClass<System.Type[]>)+40]");
											text2 = (string)0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj4 = default;
											bool flag14 = obj4 == null;
											typeFromHandle3 = typeFromHandle5;
											vector2 = (Vector2)num6;
											num9 = num6;
											vector = (Vector2)quaternion.x;
											array2 = null;
											num4 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1742 @ rdx_v135 (Il2CppClass<System.Type[]>)+40]");
											text = (string)0;
											typeFromHandle2 = (Component)(object)typeFromHandle5;
											if (flag14)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												Type type4 = default;
												throw type4;
											}
										}
										bool flag15 = array3.Length <= 0;
										vector2 = (Vector2)num6;
										num9 = num6;
										vector = (Vector2)quaternion.x;
										array2 = null;
										num4 = 0;
										if (!flag15)
										{
											array3[0] = typeFromHandle5;
											Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(HorizontalLayoutGroup));
											bool flag16 = (object)typeFromHandle6 == null;
											text2 = null;
											typeFromHandle3 = typeof(HorizontalLayoutGroup);
											if (!flag16)
											{
												nint num23 = (nint)array3;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1770 @ rdx_v133 (Il2CppClass<System.Type[]>)+40]");
												text2 = (string)0;
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
												object obj5 = default;
												bool flag17 = obj5 == null;
												typeFromHandle3 = typeFromHandle6;
												vector2 = (Vector2)num6;
												num9 = num6;
												vector = (Vector2)quaternion.x;
												array2 = null;
												num4 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1770 @ rdx_v133 (Il2CppClass<System.Type[]>)+40]");
												string text5 = (string)0;
												Type type5 = typeFromHandle6;
												if (flag17)
												{
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
													Type type6 = default;
													throw type6;
												}
											}
											bool flag18 = array3.Length <= 1;
											vector2 = (Vector2)num6;
											num9 = num6;
											vector = (Vector2)quaternion.x;
											array2 = null;
											num4 = 0;
											if (!flag18)
											{
												array3[1] = typeFromHandle6;
												Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(ContentSizeFitter));
												bool flag19 = (object)typeFromHandle7 == null;
												text2 = null;
												typeFromHandle3 = typeof(ContentSizeFitter);
												if (!flag19)
												{
													nint num24 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1798 @ rdx_v131 (Il2CppClass<System.Type[]>)+40]");
													text2 = (string)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj6 = default;
													bool flag20 = obj6 == null;
													typeFromHandle3 = typeFromHandle7;
													vector2 = (Vector2)num6;
													num9 = num6;
													vector = (Vector2)quaternion.x;
													array2 = null;
													num4 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1798 @ rdx_v131 (Il2CppClass<System.Type[]>)+40]");
													string text6 = (string)0;
													Type type7 = typeFromHandle7;
													if (flag20)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type8 = default;
														throw type8;
													}
												}
												bool flag21 = array3.Length <= 2;
												vector2 = (Vector2)num6;
												num9 = num6;
												vector = (Vector2)quaternion.x;
												array2 = null;
												num4 = 0;
												if (!flag21)
												{
													array3[2] = typeFromHandle7;
													GameObject gameObject2 = new GameObject("NamePlate", array3);
													bool flag22 = (object)gameObject2 == null;
													vector2 = (Vector2)num6;
													num9 = num6;
													vector = (Vector2)quaternion.x;
													array2 = array3;
													num4 = 0;
													text = "NamePlate";
													typeFromHandle2 = (Component)(object)gameObject2;
													if (!flag22)
													{
														Transform transform3 = gameObject2.transform;
														bool flag23 = (object)transform3 == null;
														vector2 = (Vector2)num6;
														num9 = num6;
														vector = (Vector2)quaternion.x;
														array2 = array3;
														num4 = 0;
														text = (string)(object)typeof(RectTransform);
														typeFromHandle2 = (Component)(object)gameObject2;
														if (!flag23)
														{
															bool flag24 = (object)transform3.GetType() != typeof(RectTransform);
															Transform transform4 = null;
															if (!flag24)
															{
																transform4 = transform3;
															}
															bool flag25 = (object)transform4 == null;
															vector2 = (Vector2)num6;
															num9 = num6;
															vector = (Vector2)quaternion.x;
															array2 = array3;
															num4 = 0;
															num5 = (nint)typeof(RectTransform);
															if (flag25)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																goto IL_1a7d;
															}
															transform4.SetParent(transform2, worldPositionStays: false);
															((RectTransform)transform4).anchorMax = (Vector2)num6;
															((RectTransform)transform4).anchorMin = (Vector2)num6;
															if (num > 0f)
															{
															}
															((RectTransform)transform4).pivot = (Vector2)num6;
															((RectTransform)transform4).anchoredPosition = (Vector2)num6;
															HorizontalLayoutGroup component2 = gameObject2.GetComponent<HorizontalLayoutGroup>();
															bool flag26 = !(0f > nameOffset);
															vector = (Vector2)nameOffset;
															if (!flag26)
															{
																vector = (Vector2)0;
															}
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
															object obj7 = default;
															int num25 = obj7 + 14;
															int bottom = default;
															int right = default;
															int left = default;
															RectOffset rectOffset = new RectOffset(left, right, 0, bottom);
															if (num > 0f)
															{
																right = 14;
																left = num25;
															}
															else
															{
																right = num25;
																left = 14;
															}
															bool flag27 = (object)component2 == null;
															vector2 = (Vector2)num6;
															num9 = num6;
															array2 = (Type[])right;
															num4 = 0;
															text = (string)left;
															typeFromHandle2 = (Component)(object)rectOffset;
															if (!flag27)
															{
																component2.padding = rectOffset;
																component2.spacing = 8f;
																component2.childAlignment = TextAnchor.MiddleCenter;
																component2.childControlWidth = true;
																component2.childControlHeight = true;
																component2.childForceExpandWidth = false;
																component2.childForceExpandHeight = false;
																ContentSizeFitter component3 = gameObject2.GetComponent<ContentSizeFitter>();
																bool flag28 = (object)component3 == null;
																vector2 = (Vector2)num6;
																num9 = 8f;
																array2 = null;
																num4 = 0;
																text = (string)0;
																typeFromHandle2 = (Component)(object)gameObject2;
																if (!flag28)
																{
																	component3.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
																	component3.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
																	RectTransform rectTransform2 = CreateLine((RectTransform)transform4, "Line");
																	bool flag29 = (object)rectTransform2 == null;
																	vector2 = (Vector2)num6;
																	num9 = 8f;
																	array2 = (Type[])(object)"Line";
																	num4 = 0;
																	text = (string)(object)transform4;
																	typeFromHandle2 = this;
																	if (!flag29)
																	{
																		GameObject gameObject3 = rectTransform2.gameObject;
																		bool flag30 = (object)gameObject3 == null;
																		vector2 = (Vector2)num6;
																		num9 = 8f;
																		array2 = (Type[])(object)"Line";
																		num4 = 0;
																		text = null;
																		typeFromHandle2 = rectTransform2;
																		if (!flag30)
																		{
																			LayoutElement layoutElement = gameObject3.AddComponent<LayoutElement>();
																			bool flag31 = (object)layoutElement == null;
																			vector2 = (Vector2)num6;
																			num9 = 8f;
																			array2 = (Type[])(object)"Line";
																			num4 = 0;
																			text = (string)0;
																			typeFromHandle2 = (Component)(object)gameObject3;
																			if (!flag31)
																			{
																				nint num26 = (nint)layoutElement;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1944 @ r8_v44 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
																				num4 = 0;
																				layoutElement.ignoreLayout = true;
																				rectTransform2.anchorMin = (Vector2)num6;
																				rectTransform2.anchorMax = (Vector2)num6;
																				rectTransform2.pivot = (Vector2)num6;
																				rectTransform2.anchoredPosition = (Vector2)num6;
																				num9 = lineThickness;
																				rectTransform2.sizeDelta = (Vector2)num6;
																				Type[] array4 = new Type[2];
																				Type typeFromHandle8 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																				bool flag32 = array4 == null;
																				vector2 = (Vector2)num6;
																				vector = (Vector2)num6;
																				array2 = null;
																				text = null;
																				typeFromHandle2 = (Component)(object)typeof(RectTransform);
																				if (!flag32)
																				{
																					bool flag33 = (object)typeFromHandle8 == null;
																					text2 = null;
																					typeFromHandle3 = typeof(RectTransform);
																					if (!flag33)
																					{
																						nint num27 = (nint)array4;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2034 @ rdx_v127 (Il2CppClass<System.Type[]>)+40]");
																						text2 = (string)0;
																						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																						object obj8 = default;
																						bool flag34 = obj8 == null;
																						typeFromHandle3 = typeFromHandle8;
																						vector2 = (Vector2)num6;
																						vector = (Vector2)num6;
																						array2 = null;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2034 @ rdx_v127 (Il2CppClass<System.Type[]>)+40]");
																						string text7 = (string)0;
																						Type type9 = typeFromHandle8;
																						if (flag34)
																						{
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																							Type type10 = default;
																							throw type10;
																						}
																					}
																					bool flag35 = array4.Length <= 0;
																					vector2 = (Vector2)num6;
																					vector = (Vector2)num6;
																					array2 = null;
																					if (!flag35)
																					{
																						array4[0] = typeFromHandle8;
																						Type typeFromHandle9 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
																						bool flag36 = (object)typeFromHandle9 == null;
																						text2 = null;
																						typeFromHandle3 = typeof(Text);
																						if (!flag36)
																						{
																							nint num28 = (nint)array4;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2062 @ rdx_v125 (Il2CppClass<System.Type[]>)+40]");
																							text2 = (string)0;
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																							object obj9 = default;
																							bool flag37 = obj9 == null;
																							typeFromHandle3 = typeFromHandle9;
																							vector2 = (Vector2)num6;
																							vector = (Vector2)num6;
																							array2 = null;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2062 @ rdx_v125 (Il2CppClass<System.Type[]>)+40]");
																							string text8 = (string)0;
																							Type type11 = typeFromHandle9;
																							if (flag37)
																							{
																								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																								object obj10 = default;
																								throw obj10;
																							}
																						}
																						bool flag38 = array4.Length <= 1;
																						vector2 = (Vector2)num6;
																						vector = (Vector2)num6;
																						array2 = null;
																						if (!flag38)
																						{
																							array4[1] = typeFromHandle9;
																							GameObject gameObject4 = new GameObject("Name", array4);
																							bool flag39 = (object)gameObject4 == null;
																							vector2 = (Vector2)num6;
																							vector = (Vector2)num6;
																							array2 = array4;
																							num4 = 0;
																							text = "Name";
																							typeFromHandle2 = (Component)(object)gameObject4;
																							if (!flag39)
																							{
																								Transform transform5 = gameObject4.transform;
																								bool flag40 = (object)transform5 == null;
																								vector2 = (Vector2)num6;
																								vector = (Vector2)num6;
																								array2 = array4;
																								num4 = 0;
																								text = null;
																								typeFromHandle2 = (Component)(object)gameObject4;
																								if (!flag40)
																								{
																									transform5.SetParent(transform4, worldPositionStays: false);
																									Text component4 = gameObject4.GetComponent<Text>();
																									Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
																									bool flag41 = (object)component4 == null;
																									vector2 = (Vector2)num6;
																									vector = (Vector2)num6;
																									array2 = null;
																									num4 = 0;
																									text = (string)0;
																									typeFromHandle2 = (Component)(object)"LegacyRuntime.ttf";
																									if (!flag41)
																									{
																										component4.font = builtinResource;
																										component4.fontSize = labelFontSize;
																										vector = (Vector2)labelColor;
																										component4.color = (Color)(&num21);
																										component4.alignment = TextAnchor.LowerCenter;
																										component4.horizontalOverflow = HorizontalWrapMode.Overflow;
																										nint num29 = (nint)component4;
																										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2102 @ r8_v59 (Il2CppClass<UnityEngine.UI.Text>)+2D0]");
																										array2 = (Type[])0;
																										component4.raycastTarget = false;
																										Shadow shadow = gameObject4.AddComponent<Shadow>();
																										bool flag42 = (object)shadow == null;
																										vector2 = (Vector2)num6;
																										num4 = 0;
																										text = (string)0;
																										typeFromHandle2 = (Component)(object)gameObject4;
																										if (!flag42)
																										{
																											Vector2 vector3 = default;
																											shadow.effectColor = (Color)(&vector3);
																											shadow.effectDistance = (Vector2)num6;
																											if (!Application.isPlaying)
																											{
																												string key = "part_" + partKey;
																												string text9 = LanguageManager.GetText(key);
																												component4.text = text9;
																												Font currentFont = LanguageManager.GetCurrentFont();
																												if (currentFont != null)
																												{
																													component4.font = currentFont;
																												}
																												goto IL_1599;
																											}
																											LocalizedText localizedText = gameObject4.AddComponent<LocalizedText>();
																											text = partKey;
																											string newKey = "part_" + partKey;
																											bool flag43 = (object)localizedText == null;
																											vector2 = (Vector2)num6;
																											num9 = -1.5f;
																											vector = (Vector2)num6;
																											array2 = null;
																											num4 = 0;
																											typeFromHandle2 = (Component)(object)"part_";
																											if (!flag43)
																											{
																												localizedText.SetKey(newKey);
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7483]");
																												if ((nint)0 == 0)
																												{
																													_ = 1;
																												}
																												StatusDot statusDot = CreateDot((RectTransform)transform4, "Stiff", (Color)(&num21));
																												stiffDot = statusDot;
																												vector = (Vector2)painColor;
																												Color color = default;
																												StatusDot statusDot2 = CreateDot((RectTransform)transform4, "Pain", (Color)(&color));
																												typeFromHandle2 = (Component)(this + 232);
																												painDot = statusDot2;
																												if (!(0f > num))
																												{
																													goto IL_1599;
																												}
																												StatusDot statusDot3 = painDot;
																												bool flag44 = painDot == null;
																												vector2 = (Vector2)num6;
																												num9 = -1.5f;
																												array2 = (Type[])(object)"Pain";
																												num4 = (int)(&color);
																												text = (string)(object)statusDot2;
																												if (!flag44)
																												{
																													typeFromHandle2 = statusDot3.word;
																													bool flag45 = (object)statusDot3.word == null;
																													vector2 = (Vector2)num6;
																													num9 = -1.5f;
																													array2 = (Type[])(object)"Pain";
																													num4 = (int)(&color);
																													text = (string)(object)statusDot2;
																													if (!flag45)
																													{
																														Transform transform6 = statusDot3.word.transform;
																														bool flag46 = (object)transform6 == null;
																														vector2 = (Vector2)num6;
																														num9 = -1.5f;
																														array2 = (Type[])(object)"Pain";
																														num4 = (int)(&color);
																														text = null;
																														if (!flag46)
																														{
																															transform6.SetAsFirstSibling();
																															typeFromHandle2 = (Component)(object)painDot;
																															bool flag47 = painDot == null;
																															vector2 = (Vector2)num6;
																															num9 = -1.5f;
																															array2 = (Type[])(object)"Pain";
																															num4 = (int)(&color);
																															text = null;
																															if (!flag47)
																															{
																																bool flag48 = ((UnityEngine.Object)typeFromHandle2).m_CachedPtr == (IntPtr)0;
																																vector2 = (Vector2)num6;
																																num9 = -1.5f;
																																array2 = (Type[])(object)"Pain";
																																num4 = (int)(&color);
																																text = null;
																																typeFromHandle2 = (Component)(nint)((UnityEngine.Object)typeFromHandle2).m_CachedPtr;
																																if (!flag48)
																																{
																																	((Transform)(nint)((UnityEngine.Object)typeFromHandle2).m_CachedPtr).SetAsFirstSibling();
																																	typeFromHandle2 = (Component)(object)stiffDot;
																																	bool flag49 = stiffDot == null;
																																	vector2 = (Vector2)num6;
																																	num9 = -1.5f;
																																	array2 = (Type[])(object)"Pain";
																																	num4 = (int)(&color);
																																	text = null;
																																	if (!flag49)
																																	{
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v881 @ rcx_v17 (UnityEngine.Component)+38]");
																																		typeFromHandle2 = (Component)0;
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v881 @ rcx_v17 (UnityEngine.Component)+38]");
																																		bool flag50 = (nint)0 == 0;
																																		vector2 = (Vector2)num6;
																																		num9 = -1.5f;
																																		array2 = (Type[])(object)"Pain";
																																		num4 = (int)(&color);
																																		text = null;
																																		if (!flag50)
																																		{
																																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v881 @ rcx_v17 (UnityEngine.Component)+38]");
																																			Transform transform7 = ((Component)0).transform;
																																			bool flag51 = (object)transform7 == null;
																																			vector2 = (Vector2)num6;
																																			num9 = -1.5f;
																																			array2 = (Type[])(object)"Pain";
																																			num4 = (int)(&color);
																																			text = null;
																																			if (!flag51)
																																			{
																																				transform7.SetAsFirstSibling();
																																				typeFromHandle2 = (Component)(object)stiffDot;
																																				bool flag52 = stiffDot == null;
																																				vector2 = (Vector2)num6;
																																				num9 = -1.5f;
																																				array2 = (Type[])(object)"Pain";
																																				num4 = (int)(&color);
																																				text = null;
																																				if (!flag52)
																																				{
																																					bool flag53 = ((UnityEngine.Object)typeFromHandle2).m_CachedPtr == (IntPtr)0;
																																					vector2 = (Vector2)num6;
																																					num9 = -1.5f;
																																					array2 = (Type[])(object)"Pain";
																																					num4 = (int)(&color);
																																					text = null;
																																					typeFromHandle2 = (Component)(nint)((UnityEngine.Object)typeFromHandle2).m_CachedPtr;
																																					if (!flag53)
																																					{
																																						((Transform)(nint)((UnityEngine.Object)typeFromHandle2).m_CachedPtr).SetAsFirstSibling();
																																						goto IL_1599;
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
																							goto IL_15ba;
																						}
																					}
																					goto IL_159e;
																				}
																			}
																		}
																	}
																}
															}
														}
													}
													goto IL_15ba;
												}
											}
										}
										goto IL_159e;
									}
								}
							}
						}
						else
						{
							Transform transform8 = base.transform;
							text = null;
							typeFromHandle2 = this;
						}
					}
					goto IL_15ba;
				}
			}
			goto IL_159e;
		}
		goto IL_15ba;
		IL_15ba:
		throw new NullReferenceException();
		IL_1599:
		return gameObject;
		IL_1a7d:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		GameObject result = default;
		return result;
		IL_159e:
		throw new IndexOutOfRangeException();
	}

	private unsafe void BuildStatus(RectTransform plate, float dir)
	{
		//IL_0110: Expected VT, but got Ref
		//IL_0131: Expected VT, but got Ref
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7483]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		Color color = default;
		StatusDot statusDot = CreateDot(plate, "Stiff", (Color)(&color));
		stiffDot = statusDot;
		StatusDot statusDot2 = CreateDot(plate, "Pain", (Color)(&color));
		painDot = statusDot2;
		if (0f > dir)
		{
			StatusDot statusDot3 = painDot;
			Transform transform = statusDot3.word.transform;
			transform.SetAsFirstSibling();
			StatusDot statusDot4 = painDot;
			statusDot4.rect.SetAsFirstSibling();
			StatusDot statusDot5 = stiffDot;
			Transform transform2 = statusDot5.word.transform;
			transform2.SetAsFirstSibling();
			StatusDot statusDot6 = stiffDot;
			statusDot6.rect.SetAsFirstSibling();
		}
	}

	private unsafe StatusDot CreateDot(RectTransform plate, string name, Color color)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_010f: Expected VT, but got Obj
		//IL_013d: Expected I, but got Obj
		//IL_014d: Expected Obj, but got I
		//IL_01cf: Expected VT, but got Obj
		//IL_01fd: Expected I, but got Obj
		//IL_020d: Expected Obj, but got I
		//IL_02b7: Expected VT, but got I4
		//IL_02c7: Expected VT, but got Obj
		//IL_0302: Expected VT, but got I4
		//IL_030f: Expected VT, but got Obj
		//IL_037a: Expected VT, but got I4
		//IL_0380: Expected Obj, but got I
		//IL_0388: Expected VT, but got Obj
		//IL_03c5: Expected I, but got Obj
		//IL_03d5: Expected Obj, but got I
		//IL_041e: Expected VT, but got I4
		//IL_042b: Expected VT, but got Obj
		//IL_0d6e: Expected VT, but got I4
		//IL_052e: Expected VT, but got F4
		//IL_0daa: Expected VT, but got I4
		//IL_0db8: Expected I, but got Obj
		//IL_0557: Expected VT, but got Obj
		//IL_058e: Expected VT, but got I4
		//IL_05ce: Expected Obj, but got I
		//IL_05e5: Expected VT, but got Obj
		//IL_060a: Expected VT, but got I4
		//IL_0612: Expected Obj, but got Ref
		//IL_063d: Expected Obj, but got I
		//IL_0df3: Expected VT, but got I4
		//IL_0df9: Expected Obj, but got I
		//IL_0e01: Expected VT, but got Obj
		//IL_065a: Expected VT, but got Ref
		//IL_06a0: Expected VT, but got Obj
		//IL_06c3: Expected F4, but got VT
		//IL_06d1: Expected VT, but got I4
		//IL_06e4: Expected VT, but got Obj
		//IL_0717: Expected I, but got Obj
		//IL_0727: Expected Obj, but got I
		//IL_0750: Expected F4, but got VT
		//IL_075e: Expected VT, but got I4
		//IL_07b7: Expected VT, but got Obj
		//IL_07e5: Expected I, but got Obj
		//IL_07f5: Expected Obj, but got I
		//IL_081e: Expected F4, but got VT
		//IL_082c: Expected VT, but got I4
		//IL_08ac: Expected F4, but got VT
		//IL_08bd: Expected VT, but got I4
		//IL_08cd: Expected VT, but got Obj
		//IL_0907: Expected F4, but got VT
		//IL_0918: Expected VT, but got I4
		//IL_0925: Expected VT, but got Obj
		//IL_0960: Unknown result type (might be due to invalid IL or missing references)
		//IL_0965: Expected VT, but got Unknown
		//IL_09bd: Expected VT, but got I4
		//IL_0a0c: Expected VT, but got I4
		//IL_0a14: Expected Obj, but got I4
		//IL_0a21: Expected VT, but got Obj
		//IL_0a4f: Expected VT, but got Obj
		//IL_0a79: Expected VT, but got I4
		//IL_0a82: Expected Obj, but got I4
		//IL_0aba: Expected Obj, but got I
		//IL_0ae9: Expected VT, but got I4
		//IL_0af1: Expected Obj, but got Ref
		//IL_0afe: Expected VT, but got Obj
		//IL_0b49: Expected VT, but got I4
		//IL_0b52: Expected Obj, but got I4
		//IL_0b5f: Expected VT, but got Obj
		//IL_0b8d: Expected VT, but got Obj
		//IL_0bb7: Expected VT, but got I4
		//IL_0bc0: Expected Obj, but got I4
		//IL_0beb: Expected Obj, but got I
		//IL_0c28: Expected VT, but got I4
		//IL_0c2e: Expected Obj, but got I
		//IL_0c37: Expected VT, but got Obj
		//IL_0e8c: Expected VT, but got I4
		//IL_0e92: Expected Obj, but got I
		//IL_0e9a: Expected VT, but got Obj
		//IL_0c69: Expected VT, but got Ref
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = name;
		Color color2 = color;
		string text2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_0ca1;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v431 @ rdx_v80 (Il2CppClass<System.Type[]>)+40]");
			text2 = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			bool flag2 = obj == null;
			text = name;
			color2 = color;
			runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
			if (flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				Type type = default;
				throw type;
			}
		}
		GameObject gameObject;
		StatusDot statusDot;
		float num4;
		float num6;
		if (array.Length > 0)
		{
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v698 @ rdx_v78 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				text = name;
				color2 = color;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			if (array.Length > 1)
			{
				array[1] = typeFromHandle2;
				Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
				if ((object)typeFromHandle3 != null)
				{
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v823 @ rdx_v76 (Il2CppClass<System.Type[]>)+40]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj5 = default;
					bool flag4 = obj5 == null;
					text = name;
					color2 = color;
					Type type4 = typeFromHandle3;
					if (flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type5 = default;
						throw type5;
					}
				}
				if (array.Length > 2)
				{
					array[2] = typeFromHandle3;
					gameObject = new GameObject(name, array);
					bool flag5 = (object)gameObject == null;
					text = (string)(object)array;
					color2 = (Color)0;
					text2 = name;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						Transform transform = gameObject.transform;
						bool flag6 = (object)transform == null;
						text = (string)(object)array;
						color2 = (Color)0;
						text2 = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag6)
						{
							transform.SetParent(plate, worldPositionStays: false);
							num4 = (float)labelFontSize * 0.5f;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180003030");
							LayoutElement component = gameObject.GetComponent<LayoutElement>();
							bool flag7 = (object)component == null;
							text = null;
							color2 = (Color)0;
							text2 = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag7)
							{
								component.minWidth = num4;
								component.preferredWidth = num4;
								component.minHeight = num4;
								nint num5 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1023 @ r8_v18 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
								text = (string)0;
								component.preferredHeight = num4;
								statusDot = new StatusDot();
								Transform transform2 = gameObject.transform;
								bool flag8 = statusDot == null;
								num6 = num4;
								color2 = (Color)0;
								text2 = null;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag8)
								{
									if ((object)transform2 == null)
									{
										statusDot.rect = null;
										goto IL_04ed;
									}
									bool flag9 = (object)transform2.GetType() != typeof(RectTransform);
									Transform transform3 = null;
									if (!flag9)
									{
										transform3 = transform2;
									}
									bool flag10 = (object)transform3 == null;
									num6 = num4;
									text = (string)(object)typeof(RectTransform);
									color2 = (Color)0;
									if (!flag10)
									{
										statusDot.rect = (RectTransform)transform3;
										bool flag11 = (object)transform2.GetType() != typeof(RectTransform);
										Transform transform4 = null;
										if (!flag11)
										{
											transform4 = transform2;
										}
										bool flag12 = (object)transform4 == null;
										num6 = num4;
										text = (string)(object)typeof(RectTransform);
										color2 = (Color)0;
										nint num7 = (nint)typeof(RectTransform);
										if (!flag12)
										{
											goto IL_04ed;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
									goto IL_0ce6;
								}
							}
						}
					}
					goto IL_0ca1;
				}
			}
		}
		goto IL_0ce6;
		IL_0ce6:
		return (StatusDot)(object)new IndexOutOfRangeException();
		IL_04ed:
		Image image = (statusDot.image = gameObject.GetComponent<Image>());
		float num8 = num4 * 0.5f;
		statusDot.color = (Color)color.r;
		RoundedSprite.Apply(statusDot.image, num8);
		runtimeTypeHandle = (RuntimeTypeHandle)statusDot.image;
		bool flag13 = (object)statusDot.image == null;
		num6 = num8;
		num4 = color.r;
		text = null;
		color2 = (Color)0;
		text2 = (string)(object)image;
		if (!flag13)
		{
			IntPtr value = runtimeTypeHandle.value;
			num4 = color.r;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1084 @ r8_v22 (System.IntPtr)+2B0]");
			text = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1084 @ r8_v22 (System.IntPtr)+2A8] (should have been resolved before IL gen)");
			runtimeTypeHandle = (RuntimeTypeHandle)statusDot.image;
			bool flag14 = (object)statusDot.image == null;
			num6 = num8;
			color2 = (Color)0;
			float num9 = default;
			text2 = (string)(&num9);
			if (!flag14)
			{
				IntPtr value2 = runtimeTypeHandle.value;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1086 @ r8_v24 (System.IntPtr)+2D0]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1086 @ r8_v24 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
				Shadow shadow = gameObject.AddComponent<Shadow>();
				bool flag15 = (object)shadow == null;
				num6 = num8;
				color2 = (Color)0;
				text2 = (string)0;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag15)
				{
					shadow.effectColor = (Color)(&num9);
					Vector2 vector = default;
					shadow.effectDistance = vector;
					string text3 = name + "Word";
					Type[] array2 = new Type[2];
					Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					bool flag16 = array2 == null;
					num6 = num8;
					num4 = (float)vector;
					text = null;
					color2 = (Color)0;
					text2 = null;
					runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
					if (!flag16)
					{
						if ((object)typeFromHandle4 != null)
						{
							nint num10 = (nint)array2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1133 @ rdx_v72 (Il2CppClass<System.Type[]>)+40]");
							object obj6 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj7 = default;
							bool flag17 = obj7 == null;
							num6 = num8;
							num4 = (float)vector;
							text = null;
							color2 = (Color)0;
							Type type6 = typeFromHandle4;
							if (flag17)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								Type type7 = default;
								throw type7;
							}
						}
						if (array2.Length > 0)
						{
							array2[0] = typeFromHandle4;
							Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
							if ((object)typeFromHandle5 != null)
							{
								nint num11 = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1161 @ rdx_v70 (Il2CppClass<System.Type[]>)+40]");
								object obj8 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj9 = default;
								bool flag18 = obj9 == null;
								num6 = num8;
								num4 = (float)vector;
								text = null;
								color2 = (Color)0;
								Type type8 = typeFromHandle5;
								if (flag18)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									IntPtr intPtr = default;
									throw intPtr;
								}
							}
							if (array2.Length > 1)
							{
								array2[1] = typeFromHandle5;
								GameObject gameObject2 = new GameObject(text3, array2);
								bool flag19 = (object)gameObject2 == null;
								num6 = num8;
								num4 = (float)vector;
								text = (string)(object)array2;
								color2 = (Color)0;
								text2 = text3;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
								if (!flag19)
								{
									Transform transform5 = gameObject2.transform;
									bool flag20 = (object)transform5 == null;
									num6 = num8;
									num4 = (float)vector;
									text = (string)(object)array2;
									color2 = (Color)0;
									text2 = null;
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
									if (!flag20)
									{
										transform5.SetParent(plate, worldPositionStays: false);
										Text component2 = gameObject2.GetComponent<Text>();
										runtimeTypeHandle = (RuntimeTypeHandle)(statusDot + 56);
										statusDot.word = component2;
										num4 = (float)labelFontSize * 0.8f;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
										bool flag21 = (object)statusDot.word == null;
										num6 = num8;
										text = null;
										color2 = (Color)0;
										text2 = null;
										if (!flag21)
										{
											int num12 = default;
											statusDot.word.fontSize = num12;
											bool flag22 = (object)statusDot.word == null;
											num6 = num8;
											text = null;
											color2 = (Color)0;
											text2 = (string)num12;
											runtimeTypeHandle = (RuntimeTypeHandle)statusDot.word;
											if (!flag22)
											{
												statusDot.word.supportRichText = true;
												runtimeTypeHandle = (RuntimeTypeHandle)statusDot.word;
												bool flag23 = (object)statusDot.word == null;
												num6 = num8;
												text = null;
												color2 = (Color)0;
												text2 = (string)1;
												if (!flag23)
												{
													IntPtr value3 = runtimeTypeHandle.value;
													num4 = color.r;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1187 @ r8_v33 (System.IntPtr)+2B0]");
													text = (string)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1187 @ r8_v33 (System.IntPtr)+2A8] (should have been resolved before IL gen)");
													bool flag24 = (object)statusDot.word == null;
													num6 = num8;
													color2 = (Color)0;
													text2 = (string)(&num9);
													runtimeTypeHandle = (RuntimeTypeHandle)statusDot.word;
													if (!flag24)
													{
														statusDot.word.alignment = TextAnchor.MiddleCenter;
														bool flag25 = (object)statusDot.word == null;
														num6 = num8;
														text = null;
														color2 = (Color)0;
														text2 = (string)4;
														runtimeTypeHandle = (RuntimeTypeHandle)statusDot.word;
														if (!flag25)
														{
															statusDot.word.horizontalOverflow = HorizontalWrapMode.Overflow;
															runtimeTypeHandle = (RuntimeTypeHandle)statusDot.word;
															bool flag26 = (object)statusDot.word == null;
															num6 = num8;
															text = null;
															color2 = (Color)0;
															text2 = (string)1;
															if (!flag26)
															{
																IntPtr value4 = runtimeTypeHandle.value;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1189 @ r8_v37 (System.IntPtr)+2D0]");
																text = (string)0;
																Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1189 @ r8_v37 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
																Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
																bool flag27 = (object)statusDot.word == null;
																num6 = num8;
																color2 = (Color)0;
																text2 = (string)0;
																runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
																if (!flag27)
																{
																	statusDot.word.font = builtinResource;
																	Shadow shadow2 = gameObject2.AddComponent<Shadow>();
																	bool flag28 = (object)shadow2 == null;
																	num6 = num8;
																	text = null;
																	color2 = (Color)0;
																	text2 = (string)0;
																	runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
																	if (!flag28)
																	{
																		shadow2.effectColor = (Color)(&num9);
																		shadow2.effectDistance = vector;
																		gameObject.SetActive(value: false);
																		gameObject2.SetActive(value: false);
																		return statusDot;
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
								goto IL_0ca1;
							}
						}
						goto IL_0ce6;
					}
				}
			}
		}
		goto IL_0ca1;
		IL_0ca1:
		throw new NullReferenceException();
	}

	private unsafe RectTransform CreateLine(RectTransform parent, string name)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_0042: Expected VT, but got Obj
		//IL_0075: Expected I, but got Obj
		//IL_0085: Expected Obj, but got I
		//IL_00ae: Expected VT, but got Obj
		//IL_00ff: Expected VT, but got Obj
		//IL_012d: Expected I, but got Obj
		//IL_013d: Expected Obj, but got I
		//IL_01db: Expected I, but got Obj
		//IL_01eb: Expected VT, but got Obj
		//IL_0222: Expected I, but got Obj
		//IL_0238: Expected VT, but got Obj
		//IL_052e: Expected I, but got Obj
		//IL_053c: Expected I, but got Obj
		//IL_02e7: Expected I, but got Obj
		//IL_02ed: Expected Obj, but got I
		//IL_02f5: Expected VT, but got Obj
		//IL_0310: Expected VT, but got Ref
		//IL_0318: Expected I, but got Obj
		//IL_0328: Expected Obj, but got I
		//IL_0367: Expected I, but got Obj
		//IL_038f: Expected VT, but got I4
		//IL_03c0: Expected Obj, but got I
		//IL_03d0: Expected Obj, but got I
		//IL_03f6: Expected VT, but got I
		//IL_045a: Expected Obj, but got I
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = name;
		string text2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (flag)
		{
			goto IL_049d;
		}
		if ((object)typeFromHandle != null)
		{
			nint num = (nint)array;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ rdx_v30 (Il2CppClass<System.Type[]>)+40]");
			text2 = (string)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
			object obj = default;
			bool flag2 = obj == null;
			text = name;
			runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
			if (flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
				Type type = default;
				throw type;
			}
		}
		Transform transform2;
		if (array.Length > 0)
		{
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v441 @ rdx_v28 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				text = name;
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
				text = (string)(object)array;
				nint num3 = unchecked((nint)null);
				text2 = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					text = (string)(object)array;
					num3 = unchecked((nint)null);
					text2 = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						transform2 = null;
						if (!flag6)
						{
							transform2 = transform;
						}
						bool flag7 = (object)transform2 == null;
						text = (string)(object)array;
						num3 = unchecked((nint)null);
						nint num4 = (nint)typeof(RectTransform);
						if (flag7)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							goto IL_04e2;
						}
						transform2.SetParent(parent, worldPositionStays: false);
						Vector2 vector = default;
						((RectTransform)transform2).anchorMax = vector;
						((RectTransform)transform2).anchorMin = vector;
						Image component = gameObject.GetComponent<Image>();
						bool flag8 = (object)component == null;
						float num5 = 0.5f;
						text = null;
						num3 = unchecked((nint)null);
						text2 = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag8)
						{
							object obj5 = default;
							component.color = (Color)(&obj5);
							nint num6 = (nint)component;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v549 @ r8_v12 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
							text = (string)0;
							component.raycastTarget = false;
							if (!Application.isPlaying)
							{
								goto IL_0498;
							}
							num3 = (nint)lineImages;
							bool flag9 = lineImages == null;
							num5 = 0.5f;
							text2 = null;
							runtimeTypeHandle = (RuntimeTypeHandle)0;
							if (!flag9)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v284 @ r9_v1 (Il2CppMethodInfo)+1C]");
								_ = (nint)0 + (nint)1;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v284 @ r9_v1 (Il2CppMethodInfo)+10]");
								object obj6 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v284 @ r9_v1 (Il2CppMethodInfo)+18]");
								text2 = (string)0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v284 @ r9_v1 (Il2CppMethodInfo)+10]");
								bool flag10 = (nint)0 == 0;
								num5 = 0.5f;
								runtimeTypeHandle = (RuntimeTypeHandle)0;
								if (!flag10)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v284 @ r9_v1 (Il2CppMethodInfo)+18]");
									nint num7 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v143 @ rax_v36+18]");
									if (num7 >= 0)
									{
										((List<object>)(object)lineImages).AddWithResize((object)component);
									}
									else
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v284 @ r9_v1 (Il2CppMethodInfo)+18]");
										object obj7 = (nint)0 + (nint)1;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v284 @ r9_v1 (Il2CppMethodInfo)+18]");
										nint num8 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v143 @ rax_v36+18]");
										if (num8 >= 0)
										{
											goto IL_04e2;
										}
									}
									goto IL_0498;
								}
							}
						}
					}
				}
				goto IL_049d;
			}
		}
		goto IL_04e2;
		IL_049d:
		throw new NullReferenceException();
		IL_04e2:
		return (RectTransform)(object)new IndexOutOfRangeException();
		IL_0498:
		return (RectTransform)transform2;
	}

	private unsafe static void AddShadow(GameObject go)
	{
		//IL_0024: Expected VT, but got Ref
		Shadow shadow = go.AddComponent<Shadow>();
		object obj = default;
		shadow.effectColor = (Color)(&obj);
		Vector2 effectDistance = default;
		shadow.effectDistance = effectDistance;
	}

	public TargetManager()
	{
		//IL_00d0: Expected VT, but got I
		//IL_0017: Expected VT, but got I
		//IL_0029: Expected VT, but got I
		//IL_0038: Expected I4, but got I8
		Color color = default;
		stiffColor = color;
		spinSpeed = 25f;
		idleAlpha = 0.6f;
		painColor = color;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		labelColor = (Color)0;
		List<Image> list = new List<Image>();
		lineImages = list;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		tintColor = (Color)0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		tintTargetColor = (Color)0;
		shownPainSeconds = -1;
		followGroups = new List<CanvasGroup>();
	}
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Spine;
using Spine.Unity;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.Serialization;
using UnityEngine.UI;
using WRMY.Lobby;

[RequireComponent(typeof(Slider))]
public class BraPeekSlider : MonoBehaviour, IPointerDownHandler, IEventSystemHandler, IPointerUpHandler
{
	public enum Target
	{
		Bra = 0,
		Panty = 1
	}

	[CompilerGenerated]
	private sealed class _003CSnapBack_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public BraPeekSlider _003C_003E4__this;

		public float from;

		public bool shake;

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
		public _003CSnapBack_003Ed__43(int _003C_003E1__state)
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
			//IL_0014: Expected I4, but got I8
			//IL_00a9: Expected I4, but got I8
			//IL_031b: Expected I4, but got Obj
			//IL_017d: Expected F4, but got I4
			BraPeekSlider braPeekSlider = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null && (object)braPeekSlider.slider != null)
				{
					braPeekSlider.slider.interactable = false;
					_003Ct_003E5__2 = 0f;
					goto IL_00ec;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_02ff;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				float num = deltaTime + _003Ct_003E5__2;
				_003Ct_003E5__2 = num;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_00ec;
				}
			}
			goto IL_030d;
			IL_02ff:
			return false;
			IL_030d:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_00ec:
			if (braPeekSlider.snapDuration > _003Ct_003E5__2)
			{
				float num2 = _003Ct_003E5__2 / braPeekSlider.snapDuration;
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
				if ((object)braPeekSlider.slider != null)
				{
					float num3 = 0f - from;
					float num4 = num3 * num2;
					float value = num4 + from;
					braPeekSlider.slider.value = value;
					if (shake && braPeekSlider.handleVisual != null)
					{
						Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
						if ((object)braPeekSlider.handleVisual == null)
						{
							goto IL_030d;
						}
						Vector2 anchoredPosition = default;
						braPeekSlider.handleVisual.anchoredPosition = anchoredPosition;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}
			else if ((object)braPeekSlider.slider != null)
			{
				braPeekSlider.slider.value = 0f;
				braPeekSlider.lastValue = 0f;
				if ((object)braPeekSlider.slider != null)
				{
					braPeekSlider.slider.interactable = true;
					braPeekSlider.snapRoutine = null;
					goto IL_02ff;
				}
			}
			goto IL_030d;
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

	private const int BraMaxStep = 10;

	private const int PantyStates = 4;

	[Tooltip("Bra = 2-1 Boobs sleep cut. Panty = body Spine of pose 2-2 / 3 (panty, panty_, panty_wet slots)")]
	[SerializeField]
	private Target target;

	[SerializeField]
	private SkeletonGraphic cutSkeleton;

	[SerializeField]
	private string braSlotName;

	[SerializeField]
	private BodyPoseController bodyPoseController;

	[Header("Speed Penalty")]
	[Tooltip("Safe speed when deeply asleep (relaxation 200). Bar lengths per second (0.5 = full bar in 2 seconds)")]
	[FormerlySerializedAs("safeSpeed")]
	[SerializeField]
	private float deepSafeSpeed;

	[Tooltip("Safe speed when barely asleep (relaxation 100)")]
	[SerializeField]
	private float shallowSafeSpeed;

	[Tooltip("Relaxation lost for moving the full bar at twice the safe speed. Faster movement scales this up")]
	[SerializeField]
	private float penaltyScale;

	[Tooltip("How quickly the measured speed follows the actual handle movement. Lower = smoother but slower to react")]
	[SerializeField]
	private float speedSmoothing;

	[Tooltip("How quickly accumulated penalty is drained into relaxation. Lower = slower, smoother gauge decrease")]
	[SerializeField]
	private float penaltyDrainRate;

	[Header("Speed Warning Visual")]
	[Tooltip("Glow image behind the finger handle")]
	[SerializeField]
	private Graphic handleGlow;

	[Tooltip("Finger image (a child of the slider's Handle, so it can shake without moving the handle itself)")]
	[SerializeField]
	private RectTransform handleVisual;

	[SerializeField]
	private Color calmGlowColor;

	[SerializeField]
	private Color warningGlowColor;

	[Tooltip("Max shake distance in pixels when moving at twice the safe speed")]
	[SerializeField]
	private float shakeAmount;

	[Header("Snap Back")]
	[Tooltip("Relaxation lost when released from the very top (scales with how high it was). Releasing in the lowest step is safe")]
	[SerializeField]
	private float snapPenalty;

	[Tooltip("Seconds the handle takes to snap back to the bottom")]
	[SerializeField]
	private float snapDuration;

	[Tooltip("Handle shake in pixels while snapping")]
	[SerializeField]
	private float snapShake;

	[SerializeField]
	private AudioClip snapSound;

	private Slider slider;

	private bool held;

	private Coroutine snapRoutine;

	private Vector2 handleVisualBasePos;

	private int currentStep;

	private float lastValue;

	private float smoothedSpeed;

	private float pendingPenalty;

	public bool StirAgitated { get; private set; }

	public float Activity
	{
		get
		{
			//IL_006b: Expected F4, but got I4
			if (!held || currentStep <= 0)
			{
				return 0f;
			}
			float value = slider.value;
			object obj = default;
			return (float)obj + 1f;
		}
	}

	private static bool IsStirring
	{
		get
		{
			//IL_004d: Expected I4, but got Obj
			bool flag = SleepCutController.Instance != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)SleepCutController.Instance != null)
			{
				return SleepCutController.Instance.IsStirring;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	private float SafeSpeed
	{
		get
		{
			//IL_0091: Expected F4, but got I4
			//IL_0123: Expected F4, but got I4
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			float num = massageState.relaxation - 100f;
			float num2 = num / 100f;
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
			float num3;
			if (SleepCutController.Instance != null)
			{
				float stirSafeSpeedScale = SleepCutController.Instance.StirSafeSpeedScale;
				num3 = stirSafeSpeedScale;
			}
			else
			{
				num3 = 1f;
			}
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
			float num4 = deepSafeSpeed - shallowSafeSpeed;
			float num5 = num4 * num2;
			float num6 = num5 + shallowSafeSpeed;
			return num6 * num3;
		}
	}

	private void Awake()
	{
		Slider component = GetComponent<Slider>();
		this.slider = component;
		this.slider.direction = Slider.Direction.BottomToTop;
		this.slider.wholeNumbers = false;
		this.slider.minValue = 0f;
		this.slider.maxValue = 1f;
		Slider slider = this.slider;
		UnityAction<float> call = Apply;
		slider.m_OnValueChanged.AddListener(call);
		if (handleVisual != null)
		{
			Vector2 anchoredPosition = handleVisual.anchoredPosition;
			handleVisualBasePos = anchoredPosition;
		}
	}

	private void OnDisable()
	{
		if (target == Target.Panty)
		{
			ApplyStep(0);
		}
	}

	private void OnEnable()
	{
		//IL_0036: Expected I4, but got I8
		held = false;
		snapRoutine = null;
		slider.interactable = true;
		currentStep = -1;
		lastValue = 0f;
		pendingPenalty = 0f;
		slider.SetValueWithoutNotify(0f);
		if (cutSkeleton != null)
		{
			Skeleton skeleton = cutSkeleton.Skeleton;
			if (skeleton != null)
			{
				int num;
				if (target == Target.Bra)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
					int num2 = default;
					num = num2;
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
					int num3 = default;
					bool flag = num3 <= 3;
					num = num3;
					if (!flag)
					{
						num = 3;
					}
				}
				if (num != currentStep)
				{
					currentStep = num;
					ApplyStep(num);
					if (target == Target.Bra && num >= 10)
					{
						EroUnlocks.NipplesSeen();
					}
				}
			}
		}
		UpdateWarningVisual();
	}

	private void Update()
	{
		//IL_003f: Unknown result type (might be due to invalid IL or missing references)
		//IL_0044: Expected Obj, but got Unknown
		//IL_0051: Expected I, but got Obj
		//IL_0467: Unknown result type (might be due to invalid IL or missing references)
		//IL_046c: Expected Obj, but got Unknown
		//IL_00cc: Expected F4, but got I4
		//IL_0090: Expected Obj, but got I4
		//IL_0247: Unknown result type (might be due to invalid IL or missing references)
		//IL_024c: Expected Obj, but got Unknown
		//IL_0310: Expected Obj, but got I4
		//IL_0328: Expected F4, but got I4
		float deltaTime = Time.deltaTime;
		if (!(0f < deltaTime))
		{
			return;
		}
		float value = this.slider.value;
		Slider slider = this.slider;
		float num = deltaTime - lastValue;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
		object obj = num & 0;
		nint num2 = (nint)slider;
		float value2 = slider.value;
		bool flag = snapRoutine == null;
		lastValue = deltaTime;
		if (!flag)
		{
			obj = 0;
		}
		float num3 = speedSmoothing;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
		object obj2 = num3 ^ 0;
		float num4 = (float)obj2 * deltaTime;
		float num5 = (float)obj / deltaTime;
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3430");
		float num6 = 1f - num4;
		if (!(0f > num6))
		{
			if (num6 > 1f)
			{
				num6 = 1f;
			}
		}
		else
		{
			num6 = 0f;
		}
		float num7 = num5 - smoothedSpeed;
		float num8 = num7 * num6;
		float num9 = num8 + smoothedSpeed;
		smoothedSpeed = num9;
		float safeSpeed = SafeSpeed;
		float num10 = smoothedSpeed;
		if (smoothedSpeed > safeSpeed)
		{
			float num11 = smoothedSpeed / safeSpeed;
			float num12 = num11 - 1f;
			float num13 = num12 * (float)obj;
			float num14 = num13 * penaltyScale;
			num10 = num14 + pendingPenalty;
			pendingPenalty = num10;
		}
		bool flag6;
		if (SleepCutController.Instance != null && SleepCutController.Instance.IsStirring && held)
		{
			bool flag2 = smoothedSpeed < safeSpeed;
			float num15 = smoothedSpeed - safeSpeed;
			bool flag3 = num15 == 0f;
			bool flag4 = !flag2;
			bool flag5 = !flag3;
			flag6 = flag5 & flag4;
		}
		else
		{
			flag6 = false;
		}
		StirAgitated = flag6;
		UpdateWarningVisual();
		if (0f < pendingPenalty)
		{
			float num16 = pendingPenalty;
			if (!(0.01f > pendingPenalty))
			{
				float num17 = penaltyDrainRate;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
				object obj3 = num17 ^ 0;
				float num18 = (float)obj3 * deltaTime;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B3430");
				float num19 = 1f - num18;
				float num20 = num19 * pendingPenalty;
				num16 = num20;
			}
			float num21 = pendingPenalty - num16;
			pendingPenalty = num21;
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			bool flag7 = massageState.relaxation < 100f;
			bool flag8 = !flag7;
			bool flag9 = SleepCutController.Instance != null;
			if (flag9)
			{
				flag9 = SleepCutController.Instance.IsStirring;
			}
			object obj4 = flag8 & flag9;
			bool flag10 = obj4 == null;
			float num22 = 0f;
			if (!flag10)
			{
				num22 = 100f;
			}
			float num23 = massageState.relaxation - num16;
			if (num22 < num23)
			{
				num22 = num23;
			}
			massageState.relaxation = num22;
			if ((object)MassageGaugeUI.Instance != null)
			{
				MassageGaugeUI.Instance.RefreshAll(immediate: true);
			}
			bool flag11 = bodyPoseController != null;
			bool flag12 = !flag11;
			UnityEngine.Object obj5 = null;
			if (!flag12)
			{
				bodyPoseController.RefreshComfortIdle();
				obj5 = null;
			}
			if (flag8 && 100f > massageState.relaxation)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
				SleepCutController sleepCutController = default;
				sleepCutController?.Refresh();
			}
		}
	}

	public void OnPointerDown(PointerEventData eventData)
	{
		if (snapRoutine == null)
		{
			held = true;
		}
	}

	public void OnPointerUp(PointerEventData eventData)
	{
		if (!held)
		{
			return;
		}
		held = false;
		float value = slider.value;
		float num = default;
		if (!(0f < num))
		{
			return;
		}
		if (currentStep > 0)
		{
			float num2 = num * snapPenalty;
			float num3 = num2 + pendingPenalty;
			pendingPenalty = num3;
			if (snapSound != null)
			{
				SoundManager soundManager = UnityEngine.Object.FindFirstObjectByType<SoundManager>();
				if (soundManager != null && soundManager.SE != null)
				{
					soundManager.SE.PlayOneShot(snapSound);
				}
			}
		}
		_003CSnapBack_003Ed__43 obj = new _003CSnapBack_003Ed__43(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		int num4 = currentStep ^ currentStep;
		int num5 = currentStep & num4;
		bool flag = num5 < 0;
		bool flag2 = currentStep < 0;
		bool flag3 = currentStep == 0;
		obj.from = num;
		bool flag4 = flag2 == flag;
		bool flag5 = !flag3;
		bool shake = flag5 & flag4;
		obj.shake = shake;
		Coroutine coroutine = StartCoroutine(obj);
		snapRoutine = coroutine;
	}

	[IteratorStateMachine(typeof(_003CSnapBack_003Ed__43))]
	private IEnumerator SnapBack(float from, bool shake)
	{
		_003CSnapBack_003Ed__43 obj = new _003CSnapBack_003Ed__43(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.from = from;
		obj.shake = shake;
		return obj;
	}

	private unsafe void UpdateWarningVisual()
	{
		//IL_00f7: Expected F4, but got I4
		//IL_0130: Expected VT, but got Ref
		//IL_01c9: Expected VT, but got Ref
		float safeSpeed = SafeSpeed;
		float num5;
		if (handleGlow != null)
		{
			float num = safeSpeed + safeSpeed;
			float num2 = safeSpeed * 0.5f;
			bool flag = num2 == num;
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018055B347h\"");
			if (!flag)
			{
				float num3 = smoothedSpeed - num2;
				float num4 = num - num2;
				num5 = num3 / num4;
				if (!(0f > num5))
				{
					if (num5 > 1f)
					{
						num5 = 1f;
					}
					goto IL_02e6;
				}
			}
			num5 = 0f;
			goto IL_02e6;
		}
		goto IL_013d;
		IL_02e6:
		if (0f > num5 || num5 > 1f)
		{
		}
		Vector2 vector = default;
		handleGlow.color = (Color)(&vector);
		Vector2 vector2 = default;
		vector = vector2;
		goto IL_013d;
		IL_013d:
		if (handleGlow != null && SleepCutController.Instance != null)
		{
			SleepCutController sleepCutController = SleepCutController.Instance;
			if (sleepCutController.stirDangerShown)
			{
				handleGlow.color = (Color)(&vector);
			}
		}
		if (!(handleVisual != null) || snapRoutine != null)
		{
			return;
		}
		float num6 = safeSpeed + safeSpeed;
		bool flag2 = safeSpeed == num6;
		Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"jp short 000000018055B56Ah\"");
		if (!flag2)
		{
			float num7 = smoothedSpeed - safeSpeed;
			float num8 = num6 - safeSpeed;
			float num9 = num7 / num8;
			if (!(0f > num9) && num9 > 1f)
			{
			}
		}
		Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
		handleVisual.anchoredPosition = vector2;
	}

	private void Apply(float value)
	{
		if (!(cutSkeleton != null))
		{
			return;
		}
		Skeleton skeleton = cutSkeleton.Skeleton;
		if (skeleton == null)
		{
			return;
		}
		int num2;
		if (target == Target.Bra)
		{
			float num = value * 10f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
			int num3 = default;
			num2 = num3;
		}
		else
		{
			float num4 = value * 4f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
			int num5 = default;
			bool flag = num5 <= 3;
			num2 = num5;
			if (!flag)
			{
				num2 = 3;
			}
		}
		if (num2 != currentStep)
		{
			currentStep = num2;
			ApplyStep(num2);
			if (target == Target.Bra && num2 >= 10)
			{
				EroUnlocks.NipplesSeen();
			}
		}
	}

	private void ApplyStep(int step)
	{
		//IL_0176: Expected Obj, but got I4
		//IL_01e1: Expected Obj, but got I4
		if (!(cutSkeleton != null))
		{
			return;
		}
		Skeleton skeleton = cutSkeleton.Skeleton;
		if (skeleton == null)
		{
			return;
		}
		Skeleton skeleton2 = cutSkeleton.Skeleton;
		string slotName;
		string attachmentName;
		if (target != Target.Bra)
		{
			string text;
			if (step == 0)
			{
				text = "panty";
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string text2 = $"panty{arg}";
				text = text2;
			}
			int num;
			if (bodyPoseController != null)
			{
				int pussyWetLevel = bodyPoseController.PussyWetLevel;
				num = pussyWetLevel;
			}
			else
			{
				num = 0;
			}
			Slot slot = skeleton2.FindSlot("panty");
			if (slot != null)
			{
				skeleton2.SetAttachment("panty", text);
				object obj = 0;
			}
			string text3 = text + "_";
			Slot slot2 = skeleton2.FindSlot("panty_");
			bool flag = slot2 == null;
			string text4 = null;
			if (!flag)
			{
				skeleton2.SetAttachment("panty_", text3);
				object obj = 0;
				text4 = text3;
			}
			bool flag2 = num == 0;
			string text5 = null;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg2 = default;
				string text6 = $"{text}_wet_{arg2}";
				text5 = text6;
			}
			Slot slot3 = skeleton2.FindSlot("panty_wet");
			if (slot3 == null)
			{
				return;
			}
			slotName = "panty_wet";
			attachmentName = text5;
		}
		else
		{
			bool flag3 = step == 0;
			object obj2 = braSlotName;
			if (!flag3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg3 = default;
				string text7 = $"{braSlotName}_{arg3}";
				obj2 = text7;
			}
			slotName = braSlotName;
			attachmentName = (string)obj2;
		}
		skeleton2.SetAttachment(slotName, attachmentName);
	}

	private static void SetIfSlotExists(Skeleton skeleton, string slot, string attachment)
	{
		Slot slot2 = skeleton.FindSlot(slot);
		if (slot2 != null)
		{
			skeleton.SetAttachment(slot, attachment);
		}
	}

	public BraPeekSlider()
	{
		//IL_0050: Expected VT, but got I
		//IL_006d: Expected VT, but got I
		//IL_00d4: Expected I4, but got I8
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A714C]");
		if ((nint)0 == 0)
		{
			_ = 1;
		}
		braSlotName = "Bra";
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45A20]");
		calmGlowColor = (Color)0;
		deepSafeSpeed = 0.35f;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45A30]");
		warningGlowColor = (Color)0;
		shallowSafeSpeed = 0.08f;
		penaltyScale = 15f;
		speedSmoothing = 10f;
		penaltyDrainRate = 6f;
		shakeAmount = 4f;
		snapPenalty = 60f;
		snapDuration = 0.08f;
		snapShake = 10f;
		currentStep = -1;
	}
}

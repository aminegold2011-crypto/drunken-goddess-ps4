using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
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
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null && _003C_003E4__this.slider != null)
				{
					_003C_003E4__this.slider.interactable = false;
					_003Ct_003E5__2 = 0f;
					goto IL_00ec;
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					return false;
				}
				_003C_003E1__state = -1;
				_003Ct_003E5__2 += Time.deltaTime;
				if (_003C_003E4__this == null)
				{
					return false;
				}
			}
			goto IL_00ec;
			IL_00ec:
			BraPeekSlider self = _003C_003E4__this;
			if (!(self.snapDuration > _003Ct_003E5__2))
			{
				if (self.slider == null)
				{
					return false;
				}
				self.slider.value = 0f;
				self.lastValue = 0f;
				if (self.slider == null)
				{
					return false;
				}
				self.slider.interactable = true;
				self.snapRoutine = null;
				return false;
			}
			float k = _003Ct_003E5__2 / self.snapDuration;
			k = Mathf.Clamp01(k);
			if (self.slider == null)
			{
				return false;
			}
			self.slider.value = from + (0f - from) * k;
			if (shake && self.handleVisual != null)
			{
				// HYPOTHESIS: Cpp2IL dropped the Vector2 multiply/add; shake offset from the recorded handle base position scaled by snapShake.
				self.handleVisual.anchoredPosition = self.handleVisualBasePos + UnityEngine.Random.insideUnitCircle * self.snapShake;
			}
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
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
			if (!held || currentStep <= 0)
			{
				return 0f;
			}
			// HYPOTHESIS: raw IL (RVA 0x51810) calls Slider::get_value into loc 4
			// (IL_0047-004c) but then adds loc 3 (IL_0050), a float local never
			// assigned in the lifted method; +1f is the only constant matching the
			// Activity range (0..1 slider -> 1..2).
			return slider.value + 1f;
		}
	}

	private static bool IsStirring
	{
		get
		{
			if (!(SleepCutController.Instance != null))
			{
				return false;
			}
			return SleepCutController.Instance.IsStirring;
		}
	}

	private float SafeSpeed
	{
		get
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			MassageState massageState = massageStateManager.State;
			float t = (massageState.relaxation - 100f) / 100f;
			t = Mathf.Clamp01(t);
			float scale = ((SleepCutController.Instance != null) ? SleepCutController.Instance.StirSafeSpeedScale : 1f);
			t = Mathf.Clamp01(t);
			return Mathf.Lerp(shallowSafeSpeed, deepSafeSpeed, t) * scale;
		}
	}

	private void Awake()
	{
		slider = GetComponent<Slider>();
		slider.direction = Slider.Direction.BottomToTop;
		slider.wholeNumbers = false;
		slider.minValue = 0f;
		slider.maxValue = 1f;
		slider.onValueChanged.AddListener(Apply);
		if (handleVisual != null)
		{
			handleVisualBasePos = handleVisual.anchoredPosition;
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
		held = false;
		snapRoutine = null;
		slider.interactable = true;
		currentStep = -1;
		lastValue = 0f;
		pendingPenalty = 0f;
		slider.SetValueWithoutNotify(0f);
		if (cutSkeleton != null && cutSkeleton.Skeleton != null)
		{
			// HYPOTHESIS: Cpp2IL lost the argument expression of the rounding call in OnEnable; applying the same value->step mapping as Apply (value is 0 after SetValueWithoutNotify).
			int step = ((target == Target.Bra) ? Mathf.RoundToInt(slider.value * 10f) : Mathf.Min(Mathf.RoundToInt(slider.value * 4f), 3));
			if (step != currentStep)
			{
				currentStep = step;
				ApplyStep(step);
				if (target == Target.Bra && step >= 10)
				{
					EroUnlocks.NipplesSeen();
				}
			}
		}
		UpdateWarningVisual();
	}

	private void Update()
	{
		float deltaTime = Time.deltaTime;
		if (!(0f < deltaTime))
		{
			return;
		}
		// HYPOTHESIS: the lifted IL aliases slider.value to the deltaTime local ([181F44CD0] absolute-value mask applied to the frame movement) and leaves two unused slider.value loads; intent is per-frame handle movement, so delta = |slider.value - lastValue| and lastValue = slider.value.
		float delta = Mathf.Abs(slider.value - lastValue);
		if (snapRoutine != null)
		{
			delta = 0f;
		}
		lastValue = slider.value;
		// HYPOTHESIS: lost native call @1803B3430 is Mathf.Exp; same sign-flip-plus-Exp pattern yields the smoothing alpha here and in the penalty drain.
		float alpha = Mathf.Clamp01(1f - Mathf.Exp((0f - speedSmoothing) * deltaTime));
		float targetSpeed = delta / deltaTime;
		smoothedSpeed += (targetSpeed - smoothedSpeed) * alpha;
		float safeSpeed = SafeSpeed;
		if (smoothedSpeed > safeSpeed)
		{
			pendingPenalty += (smoothedSpeed / safeSpeed - 1f) * delta * penaltyScale;
		}
		StirAgitated = SleepCutController.Instance != null && SleepCutController.Instance.IsStirring && held && smoothedSpeed > safeSpeed;
		UpdateWarningVisual();
		if (!(0f < pendingPenalty))
		{
			return;
		}
		float drain = pendingPenalty;
		if (!(0.01f > pendingPenalty))
		{
			drain = (1f - Mathf.Exp((0f - penaltyDrainRate) * deltaTime)) * pendingPenalty;
		}
		pendingPenalty -= drain;
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		bool wasHighRelaxation = !(massageState.relaxation < 100f);
		float floor = 0f;
		if (wasHighRelaxation && SleepCutController.Instance != null && SleepCutController.Instance.IsStirring)
		{
			floor = 100f;
		}
		float drained = massageState.relaxation - drain;
		if (floor < drained)
		{
			floor = drained;
		}
		massageState.relaxation = floor;
		if (MassageGaugeUI.Instance != null)
		{
			MassageGaugeUI.Instance.RefreshAll(true, -1f);
		}
		if (bodyPoseController != null)
		{
			bodyPoseController.RefreshComfortIdle();
		}
		if (wasHighRelaxation && 100f > massageState.relaxation)
		{
			// HYPOTHESIS: lost native call @180502850 resolves SleepCutController.Instance (only SleepCutController exposes Refresh(bool) here).
			SleepCutController sleepCutController = SleepCutController.Instance;
			if (sleepCutController != null)
			{
				sleepCutController.Refresh(true);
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
		// Raw IL (RVA 0x5194c) stores Slider::get_value() into loc 3 at IL_0020.
		// HYPOTHESIS: the early-return test (IL_002a) and penalty multiply
		// (IL_0067) both read loc 1, a float local never assigned in the lifted
		// method; it aliases the slider value kept in loc 3, so both derive from
		// the same `slider.value` read.
		float from = slider.value;
		if (!(0f < from))
		{
			return;
		}
		if (currentStep > 0)
		{
			pendingPenalty += from * snapPenalty;
			if (snapSound != null)
			{
				SoundManager soundManager = UnityEngine.Object.FindFirstObjectByType<SoundManager>();
				if (soundManager != null && soundManager.SE != null)
				{
					soundManager.SE.PlayOneShot(snapSound);
				}
			}
		}
		_003CSnapBack_003Ed__43 routine = new _003CSnapBack_003Ed__43(0);
		routine._003C_003E1__state = 0;
		routine._003C_003E4__this = this;
		routine.from = from;
		// The lifted sign checks (x ^ x, x & 0) fold to (currentStep >= 0) and are combined with (currentStep != 0), i.e. currentStep > 0.
		routine.shake = currentStep > 0;
		snapRoutine = StartCoroutine(routine);
	}

	[IteratorStateMachine(typeof(_003CSnapBack_003Ed__43))]
	private IEnumerator SnapBack(float from, bool shake)
	{
		_003CSnapBack_003Ed__43 routine = new _003CSnapBack_003Ed__43(0);
		routine._003C_003E1__state = 0;
		routine._003C_003E4__this = this;
		routine.from = from;
		routine.shake = shake;
		return routine;
	}

	private void UpdateWarningVisual()
	{
		float safeSpeed = SafeSpeed;
		if (handleGlow != null)
		{
			// HYPOTHESIS: Cpp2IL dropped the Color.Lerp struct call; the lifted range/clamp matches Mathf.InverseLerp(safeSpeed*0.5, safeSpeed*2, smoothedSpeed).
			float t = Mathf.InverseLerp(safeSpeed * 0.5f, safeSpeed * 2f, smoothedSpeed);
			handleGlow.color = Color.Lerp(calmGlowColor, warningGlowColor, t);
		}
		if (handleGlow != null && SleepCutController.Instance != null && SleepCutController.Instance.IsStirDanger)
		{
			// HYPOTHESIS: the stir-danger override reused the lost color temp; full warningGlowColor matches its intent.
			handleGlow.color = warningGlowColor;
		}
		if (!(handleVisual != null) || snapRoutine != null)
		{
			return;
		}
		// HYPOTHESIS: Cpp2IL dropped the Vector2 multiply/add; tooltip ("Max shake distance in pixels when moving at twice the safe speed") matches basePos + random * shakeAmount * strength.
		float strength = Mathf.InverseLerp(safeSpeed, safeSpeed * 2f, smoothedSpeed);
		handleVisual.anchoredPosition = handleVisualBasePos + UnityEngine.Random.insideUnitCircle * (shakeAmount * strength);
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
		// HYPOTHESIS: lost native call @180405B20 is the float->int rounding call (RoundToInt) used as the step mapping.
		int step = ((target == Target.Bra) ? Mathf.RoundToInt(value * 10f) : Mathf.Min(Mathf.RoundToInt(value * 4f), 3));
		if (step != currentStep)
		{
			currentStep = step;
			ApplyStep(step);
			if (target == Target.Bra && step >= 10)
			{
				EroUnlocks.NipplesSeen();
			}
		}
	}

	private void ApplyStep(int step)
	{
		// HYPOTHESIS: all three string templates below use String::Format with
		// `il2cpp_value_box` arguments that Cpp2IL lost (IL_00ab/0210/0280 note
		// `Unknown call target operand: "il2cpp_value_box"`); the boxed ints are
		// step ("panty{0}", "{0}_{1}") and wetLevel ("{0}_wet_{1}"), recovered
		// from the Format templates and the surviving locals.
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
			string text = ((step == 0) ? "panty" : $"panty{step}");
			int wetLevel = ((bodyPoseController != null) ? bodyPoseController.PussyWetLevel : 0);
			if (skeleton2.FindSlot("panty") != null)
			{
				skeleton2.SetAttachment("panty", text);
			}
			string text3 = text + "_";
			if (skeleton2.FindSlot("panty_") != null)
			{
				skeleton2.SetAttachment("panty_", text3);
			}
			string text5 = ((wetLevel == 0) ? null : $"{text}_wet_{wetLevel}");
			if (skeleton2.FindSlot("panty_wet") == null)
			{
				return;
			}
			slotName = "panty_wet";
			attachmentName = text5;
		}
		else
		{
			string text7 = ((step == 0) ? braSlotName : $"{braSlotName}_{step}");
			slotName = braSlotName;
			attachmentName = text7;
		}
		skeleton2.SetAttachment(slotName, attachmentName);
	}

	private static void SetIfSlotExists(Skeleton skeleton, string slot, string attachment)
	{
		if (skeleton.FindSlot(slot) != null)
		{
			skeleton.SetAttachment(slot, attachment);
		}
	}

	public BraPeekSlider()
	{
		// HYPOTHESIS: both glow color defaults were 16-byte literal blobs in GameAssembly that Cpp2IL could not read; [SerializeField] scene values override them at runtime.
		braSlotName = "Bra";
		calmGlowColor = new Color(1f, 1f, 1f, 0f);
		deepSafeSpeed = 0.35f;
		warningGlowColor = new Color(1f, 0.25f, 0.2f, 1f);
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

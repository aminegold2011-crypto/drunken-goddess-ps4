using System;
using System.Collections;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

public class MassageGaugeUI : MonoBehaviour
{
	[SerializeField]
	private GaugeBar relaxationGauge;

	[SerializeField]
	private Image relaxationSleepFill;

	[SerializeField]
	private float relaxationSleepFillDuration;

	[SerializeField]
	public GaugeBar arousalGauge;

	[SerializeField]
	private GaugeBar ejaculationGauge;

	[SerializeField]
	private GaugeBar orgasmGauge;

	[Tooltip("S route gauge (Gauge/S), 0~100")]
	[SerializeField]
	private GaugeBar sGauge;

	[Tooltip("M route limit gauge, 0~100")]
	[SerializeField]
	private GaugeBar limitGauge;

	[Tooltip("M1 limit gauge (separate UI from the M route one), 0~100")]
	[SerializeField]
	private GaugeBar m1LimitGauge;

	[Tooltip("M route M gauge, 0~100")]
	[SerializeField]
	private GaugeBar mGauge;

	[Tooltip("M1 tolerance exp gauge (optional)")]
	[SerializeField]
	private GaugeBar toleranceGauge;

	[Tooltip("M1 tolerance level text (key tolerance_lv, 'Lv.' + level)")]
	[SerializeField]
	private LocalizedText toleranceLevelText;

	[Header("Sleep Danger")]
	[SerializeField]
	private Color sleepDangerColor;

	[Tooltip("Blinks per second")]
	[SerializeField]
	private float sleepDangerBlinkSpeed;

	private bool sleepDanger;

	private Color sleepFillBaseColor;

	private Coroutine relaxationSleepFillRoutine;

	private Coroutine relaxationCrossRoutine;

	private float shownRelaxation;

	[Header("Rage")]
	[Tooltip("Relaxation lost each time Arin gets angry (rage +1), from any cause")]
	[SerializeField]
	private float rageRelaxationLoss;

	[Header("Text")]
	[SerializeField]
	public TMP_Text rageText;

	[SerializeField]
	public TMP_Text affectionLevelText;

	[Header("Relaxation Label")]
	[Tooltip("The 'relaxation' label. Switches to 'sleep depth' with a fade while relaxation is 100 or higher")]
	[SerializeField]
	private LocalizedText relaxationLabel;

	[SerializeField]
	private float relaxationLabelFadeDuration;

	private Coroutine relaxationLabelRoutine;

	private bool? relaxationLabelShowsSleep;

	private Text relaxationLabelText;

	private float relaxationLabelAlpha;

	private bool sGaugeAnimating;

	private bool mGaugeAnimating;

	public static MassageGaugeUI Instance { get; private set; }

	public RectTransform RelaxationRect
	{
		get
		{
			if (relaxationGauge != null)
			{
				return relaxationGauge.transform as RectTransform;
			}
			return null;
		}
	}

	public RectTransform ArousalRect
	{
		get
		{
			if (arousalGauge != null)
			{
				return arousalGauge.transform as RectTransform;
			}
			return null;
		}
	}

	public List<RectTransform> GetGaugeRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		if (relaxationGauge != null)
		{
			list.Add(relaxationGauge.transform as RectTransform);
		}
		if (arousalGauge != null)
		{
			list.Add(arousalGauge.transform as RectTransform);
		}
		return list;
	}

	public List<RectTransform> GetArousalRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		if (arousalGauge != null)
		{
			list.Add(arousalGauge.transform as RectTransform);
		}
		return list;
	}

	public List<RectTransform> GetStatRects()
	{
		List<RectTransform> list = new List<RectTransform>();
		if (affectionLevelText != null)
		{
			list.Add(affectionLevelText.rectTransform);
		}
		if (rageText != null)
		{
			list.Add(rageText.rectTransform);
		}
		return list;
	}

	public void SetSleepDanger(bool on)
	{
		if (!(relaxationSleepFill != null) || sleepDanger == on)
		{
			return;
		}
		if (!on)
		{
			// HYPOTHESIS: restore the color captured when danger mode began.
			relaxationSleepFill.color = sleepFillBaseColor;
		}
		else
		{
			sleepFillBaseColor = relaxationSleepFill.color;
		}
		sleepDanger = on;
	}

	private void Update()
	{
		if (!sleepDanger)
		{
			return;
		}
		float phase = Time.unscaledTime * sleepDangerBlinkSpeed;
		float radians = phase * (float)Math.PI;
		// Mathf.Sin (lost native call @1803B1560) drives a 0..1 blink between base and danger colors.
		float pulse = (Mathf.Sin(radians + radians) + 1f) * 0.5f;
		pulse = Mathf.Clamp01(pulse);
		if (relaxationSleepFill != null)
		{
			relaxationSleepFill.color = Color.Lerp(sleepFillBaseColor, sleepDangerColor, pulse);
		}
	}

	private void Awake()
	{
		Instance = this;
		if (relaxationLabel != null)
		{
			relaxationLabelText = relaxationLabel.GetComponent<Text>();
			if (relaxationLabelText != null)
			{
				relaxationLabelAlpha = relaxationLabelText.color.a;
			}
		}
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	private void Start()
	{
		RefreshAll(immediate: true);
	}

	public void RefreshAll(bool immediate = false, float duration = -1f)
	{
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		if (relaxationCrossRoutine != null)
		{
			StopCoroutine(relaxationCrossRoutine);
			relaxationCrossRoutine = null;
		}
		// HYPOTHESIS: Cpp2IL lost the saved-previous local; crossing checks compare the
		// previously shown relaxation against the new state value.
		float previousRelaxation = shownRelaxation;
		shownRelaxation = massageState.relaxation;
		bool crossing = false;
		if (!immediate && !(previousRelaxation < 0f))
		{
			if ((previousRelaxation > 100f && massageState.relaxation < 100f) ||
				(previousRelaxation < 100f && massageState.relaxation > 100f))
			{
				crossing = true;
			}
		}
		if (crossing)
		{
			float crossDuration = ((duration < 0f) ? relaxationSleepFillDuration : duration);
			relaxationCrossRoutine = StartCoroutine(RelaxationCrossRoutine(previousRelaxation, massageState.relaxation, crossDuration));
		}
		else
		{
			float gaugeValue = ((massageState.relaxation > 100f) ? 100f : massageState.relaxation);
			SetGauge(relaxationGauge, gaugeValue, immediate, duration);
			float sleepValue = massageState.relaxation - 100f;
			if (0f > sleepValue)
			{
				sleepValue = 0f;
			}
			else if (sleepValue > 100f)
			{
				sleepValue = 100f;
			}
			SetSleepFill(sleepValue, immediate, duration);
		}
		bool asleep = !(massageState.relaxation < 100f);
		UpdateRelaxationLabel(asleep);
		SetGauge(arousalGauge, massageState.arousal, immediate, duration);
		SetGauge(ejaculationGauge, massageState.ejaculation, immediate, duration);
		SetGauge(orgasmGauge, massageState.orgasm, immediate, duration);
		if (!sGaugeAnimating)
		{
			SetGauge(sGauge, massageState.sGauge, immediate, duration);
		}
		GaugeBar limit = (M1Massage.IsActive ? m1LimitGauge : limitGauge);
		SetGauge(limit, massageState.limit, immediate, duration);
		if (!mGaugeAnimating)
		{
			SetGauge(mGauge, massageState.mGauge, immediate, duration);
		}
		if (rageText != null)
		{
			// HYPOTHESIS: numerator clamped to 3 (baseline IL compared rageCount < 3 and
			// boxed two values for "{0}/{1}"); denominator 3.
			rageText.text = $"{Mathf.Min(massageState.rageCount, 3)}/3";
		}
		if (affectionLevelText != null)
		{
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			int affectionLevel = MassageState.GetAffectionLevel(nowPlayer.affection);
			affectionLevelText.text = string.Format("Lv.{0}", affectionLevel);
		}
	}

	public void IncrementRage()
	{
		MassageState massageState = MassageStateManager.Instance.State;
		massageState.rageCount = Mathf.Min(massageState.rageCount + 1, 4);
		massageState.relaxation = Mathf.Max(0f, massageState.relaxation - rageRelaxationLoss);
		RefreshAll();
	}

	private void SetRelaxation(float value, bool immediate, float duration)
	{
		if (relaxationCrossRoutine != null)
		{
			StopCoroutine(relaxationCrossRoutine);
			relaxationCrossRoutine = null;
		}
		// HYPOTHESIS: same lost saved-previous local as RefreshAll.
		float previousRelaxation = shownRelaxation;
		shownRelaxation = value;
		bool crossing = false;
		if (!immediate && !(previousRelaxation < 0f))
		{
			if ((previousRelaxation > 100f && value < 100f) ||
				(previousRelaxation < 100f && value > 100f))
			{
				crossing = true;
			}
		}
		if (crossing)
		{
			float crossDuration = ((duration < 0f) ? relaxationSleepFillDuration : duration);
			relaxationCrossRoutine = StartCoroutine(RelaxationCrossRoutine(previousRelaxation, value, crossDuration));
			return;
		}
		float gaugeValue = ((value > 100f) ? 100f : value);
		SetGauge(relaxationGauge, gaugeValue, immediate, duration);
		float sleepValue = value - 100f;
		if (0f > sleepValue)
		{
			sleepValue = 0f;
		}
		else if (sleepValue > 100f)
		{
			sleepValue = 100f;
		}
		SetSleepFill(sleepValue, immediate, duration);
	}

	private IEnumerator RelaxationCrossRoutine(float from, float to, float duration)
	{
		// HYPOTHESIS: lost native call @181F44CD0 is Mathf.Abs (matches |from-100|/|from-to| split).
		float firstDuration = Mathf.Abs(from - 100f) / Mathf.Abs(from - to) * duration;
		float secondDuration = duration - firstDuration;
		if (from > to)
		{
			SetSleepFill(0f, immediate: false, firstDuration);
			yield return new WaitForSeconds(firstDuration);
			SetGauge(relaxationGauge, to, immediate: false, secondDuration);
		}
		else
		{
			SetGauge(relaxationGauge, 100f, immediate: false, firstDuration);
			yield return new WaitForSeconds(firstDuration);
			SetSleepFill(to - 100f, immediate: false, secondDuration);
		}
		relaxationCrossRoutine = null;
	}

	public void SetTolerance(int level, float expRatio)
	{
		if (toleranceLevelText != null)
		{
			toleranceLevelText.SetKey("tolerance_lv", level.ToString());
		}
		if (toleranceGauge != null)
		{
			toleranceGauge.SetValue(expRatio * 100f);
		}
	}

	public void AnimateLevelGauge(bool isM, float from, float amount, float duration, Action onLevelUp)
	{
		StartCoroutine(LevelGaugeRoutine(isM, from, amount, duration, onLevelUp));
	}

	private IEnumerator LevelGaugeRoutine(bool isM, float from, float amount, float duration, Action onLevelUp)
	{
		GaugeBar gauge = (isM ? mGauge : sGauge);
		double levelsAtStart = 0.0;
		if (amount > 0f)
		{
			levelsAtStart = Math.Floor((from + amount) / 100f);
		}
		if (gauge == null)
		{
			while (levelsAtStart > 0.0)
			{
				onLevelUp?.Invoke();
				levelsAtStart -= 1.0;
			}
			yield break;
		}
		if (isM)
		{
			mGaugeAnimating = true;
		}
		else
		{
			sGaugeAnimating = true;
		}
		int crossed = 0;
		float t = 0f;
		while (true)
		{
			float progress;
			if (duration > 0f)
			{
				progress = t / duration;
				if (0f > progress)
				{
					progress = 0f;
				}
				else if (progress > 1f)
				{
					progress = 1f;
				}
			}
			else
			{
				progress = 1f;
			}
			float value = from + progress * amount;
			double levels = 0.0;
			if (amount > 0f)
			{
				levels = Math.Floor(value / 100f);
			}
			while ((double)crossed < levels)
			{
				crossed++;
				gauge.Punch();
				onLevelUp?.Invoke();
			}
			if (amount > 0f)
			{
				value -= (float)levels * 100f;
			}
			else if (value < 0f)
			{
				value = 0f;
			}
			gauge.SetValueImmediate(value);
			if (progress < 1f)
			{
				yield return null;
				t += Time.deltaTime;
				continue;
			}
			if (isM)
			{
				mGaugeAnimating = false;
			}
			else
			{
				sGaugeAnimating = false;
			}
			yield break;
		}
	}

	private void SetGauge(GaugeBar gauge, float value, bool immediate, float duration)
	{
		if (!(gauge != null))
		{
			return;
		}
		if (immediate)
		{
			gauge.SetValueImmediate(value);
		}
		else if (duration < 0f)
		{
			gauge.SetValue(value);
		}
		else
		{
			gauge.SetValue(value, duration);
		}
	}

	private void SetSleepFill(float value0to100, bool immediate, float duration)
	{
		if (!(relaxationSleepFill != null))
		{
			return;
		}
		float value = value0to100 / 100f;
		if (0f > value)
		{
			value = 0f;
		}
		else if (value > 1f)
		{
			value = 1f;
		}
		if (relaxationSleepFillRoutine != null)
		{
			StopCoroutine(relaxationSleepFillRoutine);
			relaxationSleepFillRoutine = null;
		}
		if (!immediate)
		{
			float animateDuration = ((duration < 0f) ? relaxationSleepFillDuration : duration);
			relaxationSleepFillRoutine = StartCoroutine(AnimateSleepFill(value, animateDuration));
		}
		else
		{
			relaxationSleepFill.fillAmount = value;
		}
	}

	private void UpdateRelaxationLabel(bool asleep)
	{
		if (!(relaxationLabel != null))
		{
			return;
		}
		if (relaxationLabelShowsSleep.HasValue && relaxationLabelShowsSleep.Value == asleep)
		{
			return;
		}
		// HYPOTHESIS: Cpp2IL lost the null-check ordering of the nullable; first call sets
		// instantly, later changes animate via SwapRelaxationLabel when the UI is active.
		bool wasUnset = !relaxationLabelShowsSleep.HasValue;
		relaxationLabelShowsSleep = asleep;
		string key = (asleep ? "sleep_depth" : "relaxation");
		if (relaxationLabelRoutine != null)
		{
			StopCoroutine(relaxationLabelRoutine);
		}
		if (!wasUnset && isActiveAndEnabled)
		{
			relaxationLabelRoutine = StartCoroutine(SwapRelaxationLabel(key));
		}
		else
		{
			relaxationLabel.SetKey(key);
			SetLabelAlpha(relaxationLabelAlpha);
		}
	}

	private IEnumerator SwapRelaxationLabel(string key)
	{
		float half = relaxationLabelFadeDuration * 0.5f;
		yield return FadeText(relaxationLabelText, 0f, half);
		if (relaxationLabel != null)
		{
			relaxationLabel.SetKey(key);
			yield return FadeText(relaxationLabelText, relaxationLabelAlpha, half);
		}
		relaxationLabelRoutine = null;
	}

	private void SetLabelAlpha(float alpha)
	{
		if (relaxationLabelText != null)
		{
			Color color = relaxationLabelText.color;
			color.a = alpha;
			relaxationLabelText.color = color;
		}
	}

	private static IEnumerator FadeText(Text text, float targetAlpha, float duration)
	{
		if (!(text != null))
		{
			yield break;
		}
		float start = text.color.a;
		float timer = 0f;
		while (duration > timer)
		{
			timer += Time.deltaTime;
			Color color = text.color;
			float t = ((duration > 0f) ? Mathf.Clamp01(timer / duration) : 1f);
			color.a = Mathf.Lerp(start, targetAlpha, t);
			text.color = color;
			yield return null;
		}
		if (text != null)
		{
			Color color2 = text.color;
			color2.a = targetAlpha;
			text.color = color2;
		}
	}

	private IEnumerator AnimateSleepFill(float target, float duration)
	{
		if (!(relaxationSleepFill != null))
		{
			yield break;
		}
		float start = relaxationSleepFill.fillAmount;
		float timer = 0f;
		while (duration > timer)
		{
			timer += Time.deltaTime;
			float t = timer / duration;
			if (0f > t)
			{
				t = 0f;
			}
			else if (t > 1f)
			{
				t = 1f;
			}
			relaxationSleepFill.fillAmount = start + (target - start) * t;
			yield return null;
		}
		if (relaxationSleepFill != null)
		{
			relaxationSleepFill.fillAmount = target;
		}
	}

	public MassageGaugeUI()
	{
		// Serialized scene value in MassageRoom.unity matches this default: (1, 0.25, 0.25, 1).
		sleepDangerColor = new Color(1f, 0.25f, 0.25f, 1f);
		relaxationSleepFillDuration = 0.3f;
		sleepDangerBlinkSpeed = 6f;
		shownRelaxation = -1f;
		rageRelaxationLoss = 20f;
		relaxationLabelFadeDuration = 0.4f;
		relaxationLabelAlpha = 1f;
	}
}

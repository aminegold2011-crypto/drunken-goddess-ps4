using System;
using System.Collections;
using UnityEngine;
using UnityEngine.UI;

public class TimeGaugeUI : MonoBehaviour
{
	[Header("Fill Images")]
	[SerializeField]
	private Image mainFill;

	[SerializeField]
	private Image previewFill;

	[SerializeField]
	private float fillDuration = 0.3f;

	[Header("Number Text")]
	[SerializeField]
	private Text numberText;

	[Header("Shake")]
	[SerializeField]
	private float shakeDuration = 0.35f;

	[SerializeField]
	private float shakeAmplitude = 12f;

	private const float Epsilon = 0.0001f;

	private RectTransform rectTransform;

	private Vector2 shakeOrigin;

	private Coroutine shakeRoutine;

	private Coroutine mainFillRoutine;

	private Coroutine previewFillRoutine;

	private float previewMinutes;

	private float committedMinutes;

	private MassageState State => MassageStateManager.Instance.State;

	public static bool Paused { get; set; }

	private void Awake()
	{
		rectTransform = transform as RectTransform;
		if (rectTransform != null)
		{
			shakeOrigin = rectTransform.anchoredPosition;
		}
	}

	private void Start()
	{
		Refresh(immediate: true);
	}

	public void Reserve(float minutes)
	{
		MassageState state = State;
		float remaining = state.time - previewMinutes - committedMinutes;
		if (!(Epsilon < remaining))
		{
			if (shakeRoutine != null)
			{
				StopCoroutine(shakeRoutine);
			}
			shakeRoutine = StartCoroutine(ShakeRoutine());
		}
		previewMinutes += minutes;
		Refresh(immediate: false);
	}

	public int CountAffordable(float minutesEach, int count)
	{
		MassageState state = State;
		double needed = Math.Ceiling((state.time - committedMinutes - Epsilon) / minutesEach);
		if (needed < 0.0)
		{
			return 0;
		}
		return needed > (double)count ? count : (int)needed;
	}

	public void ClearPreview()
	{
		previewMinutes = 0f;
		Refresh(immediate: false);
	}

	public void Commit(float minutes)
	{
		float committed = minutes + committedMinutes;
		previewMinutes = 0f;
		committedMinutes = committed;
		Refresh(immediate: false);
	}

	public void Drain(float minutes, float duration)
	{
		StartCoroutine(DrainRoutine(minutes, duration));
	}

	private IEnumerator DrainRoutine(float minutes, float duration)
	{
		float applied = 0f;
		float timer = 0f;
		while (duration > timer)
		{
			if (!Paused)
			{
				timer += Time.deltaTime;
			}
			float t = Mathf.Clamp01(timer / duration);
			float current = t * minutes;
			Consume(current - applied);
			applied = current;
			yield return null;
		}
		Consume(minutes - applied);
	}

	public void ConsumeRealtime(float seconds)
	{
		// Cpp2IL could not recover the body of this method (prologue only:
		// "Jump target not found in method: 0x1805D1300"). The gate tracks time
		// in minutes and Consume() takes minutes, so seconds are converted to
		// minutes; exact original expression is unverified.
		Consume(seconds / 60f);
	}

	// Recovered IL marks this private, but SleepCutController calls
	// timeGaugeUI.Consume(minutes) directly, so the real member must be accessible.
	public void Consume(float minutes)
	{
		MassageState state = State;
		float time = state.time - minutes;
		state.time = (0f < time) ? time : 0f;
		float committed = committedMinutes - minutes;
		committedMinutes = (0f < committed) ? committed : 0f;
		Refresh(immediate: true);
	}

	private void Refresh(bool immediate)
	{
		if (numberText != null)
		{
			MassageState state = State;
			float totalSeconds = state.time * 60f;
			int total = Mathf.FloorToInt(totalSeconds);
			numberText.text = string.Format("{0:00}:{1:00}", total / 60, total % 60);
		}
		MassageState state2 = State;
		float totalTime = state2.totalTime;
		if (0f < totalTime)
		{
			float timePercent = State.time / totalTime * 100f;
			float remainingPercent = (state2.time - previewMinutes - committedMinutes) / totalTime * 100f;
			SetFill(previewFill, ref previewFillRoutine, timePercent, immediate);
			SetFill(mainFill, ref mainFillRoutine, remainingPercent, immediate);
		}
	}

	private void UpdateNumber()
	{
		if (numberText != null)
		{
			float totalSeconds = State.time * 60f;
			int total = Mathf.FloorToInt(totalSeconds);
			numberText.text = string.Format("{0:00}:{1:00}", total / 60, total % 60);
		}
	}

	private void SetFill(Image image, ref Coroutine routine, float percent, bool immediate)
	{
		if (image == null)
		{
			return;
		}
		if (routine != null)
		{
			StopCoroutine(routine);
			routine = null;
		}
		float target = Mathf.Clamp01(percent / 100f);
		if (immediate)
		{
			image.fillAmount = target;
		}
		else
		{
			routine = StartCoroutine(AnimateFill(image, target));
		}
	}

	private IEnumerator AnimateFill(Image image, float target)
	{
		if (image == null)
		{
			yield break;
		}
		float start = image.fillAmount;
		float timer = 0f;
		while (timer < fillDuration)
		{
			timer += Time.deltaTime;
			float t = Mathf.Clamp01(timer / fillDuration);
			if (image == null)
			{
				yield break;
			}
			float current = start + (target - start) * t;
			image.fillAmount = current;
			yield return null;
		}
		if (image != null)
		{
			image.fillAmount = target;
		}
	}

	private void Shake()
	{
		if (shakeRoutine != null)
		{
			StopCoroutine(shakeRoutine);
		}
		shakeRoutine = StartCoroutine(ShakeRoutine());
	}

	private IEnumerator ShakeRoutine()
	{
		float timer = 0f;
		while (timer < shakeDuration)
		{
			timer += Time.deltaTime;
			// Cpp2IL lost the Vector2 construction around the unresolved
			// Mathf.Sin-like call @1803B1560. origin + sine * amplitude with a
			// linear decay is the minimal evidence-consistent reconstruction.
			float offset = Mathf.Sin(timer * 70f) * shakeAmplitude * (1f - timer / shakeDuration);
			if (rectTransform == null)
			{
				yield break;
			}
			rectTransform.anchoredPosition = shakeOrigin + new Vector2(offset, 0f);
			yield return null;
		}
		if (rectTransform != null)
		{
			rectTransform.anchoredPosition = shakeOrigin;
		}
	}
}

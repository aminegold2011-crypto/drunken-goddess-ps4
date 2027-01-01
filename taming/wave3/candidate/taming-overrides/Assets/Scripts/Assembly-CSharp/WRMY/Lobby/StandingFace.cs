using System;
using System.Collections;
using UnityEngine;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp.dll
	// (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation):
	//   OnEnable 0x19cec0, OnDisable 0x19cfb0, BlinkLoop 0x19d000
	//   (+ <BlinkLoop>d__14.MoveNext 0x22c534), BeginBlink 0x19d044,
	//   EndBlink 0x19d840, SetFace 0x19d954, Show 0x19daa0,
	//   FindDeep 0x19e4a0, Pop 0x19e77c (+ <Pop>d__25.MoveNext 0x22c904),
	//   .ctor 0x19e7cc.
	//
	// HYPOTHESIS notes (Cpp2IL lost operands at these sites):
	//   - <Pop>d__25.MoveNext: the lifted IL preserves the state-0 guard
	//     (rt == null / popDuration <= 0 returns immediately), the capture of
	//     baseScale = rt.localScale, basePos = rt.anchoredPosition, rect =
	//     rt.rect, pivot = rt.pivot, t = 0, the unscaled-delta-time loop over
	//     popDuration, the 0.4 / 0.6 phase split with Clamp01 bounds 0..1, the
	//     yield-null (state 1) resume point and the final restore of localScale
	//     and anchoredPosition.  The arithmetic itself was dropped by the lift:
	//     locals 34/37 (scale/position temporaries) are read but never written
	//     and popFrom/popPeak are never loaded in the lifted IL even though the
	//     field names and tooltip ("Size at the start of the pop and at its
	//     peak") require them.  Reconstructed as linear blends popFrom ->
	//     popPeak over the first 40% and popPeak -> 1 over the remaining 60%,
	//     with bottom = pivot.y * rect.height and anchoredPosition shifted by
	//     (scale - 1) * bottom so the bottom edge stays anchored.  popFrom =
	//     0.92, popPeak = 1.05, popDuration = 0.25 come intact from .ctor.
	//   - <BlinkLoop>d__14.MoveNext: the lifted state dispatch lost the resume
	//     branches for states 1 and 2 (state 1 falls through to `return false`
	//     and the state-2 block is missing), but all yields are intact:
	//     state 0 -> WaitForSeconds(Random.Range(blinkIntervalMin,
	//     blinkIntervalMax)) (state 1); state 1 -> Random.value count =
	//     (value < doubleBlinkChance) ? 2 : 1, i = 0; state 3 after
	//     WaitForSeconds(blinkDuration) -> EndBlink(), i++; state 2 ->
	//     WaitForSeconds(0.1f) when i > 0; BeginBlink() false breaks to the
	//     interval wait.  Reproduced as a C# iterator, so the compiler emits
	//     its own state-machine type instead of <BlinkLoop>d__14 / <Pop>d__25.
	//   - BeginBlink: Cpp2IL left the foreach enumerator calls unresolved
	//     (the lifted 0x180002430 / 0x1803EDC40 note sites); the lifted
	//     name/prefix/activeSelf tests, noBlink comma-split Trim comparison,
	//     transform.Find(prefix + closedValue) lookup and SetActive swaps are
	//     preserved and reproduced as a foreach over the Transform's children.
	//   - Show: the lifted pop trigger tests `val.GetType() == typeof(
	//     RectTransform)`; reproduced as `val as RectTransform` with a null
	//     check (equivalent for the RectTransform type).
	public class StandingFace : MonoBehaviour
	{
		public string[] parts = new string[1]
		{
			"Face"
		};

		[Header("Auto blink")]
		public bool autoBlink = true;

		public string blinkPart = "Eye";

		[Tooltip("Value of the closed-eye child (Eye_0)")]
		public string closedValue = "0";

		[Tooltip("Eye values that never blink, comma separated (closed or special eyes)")]
		public string noBlink = "0";

		public float blinkIntervalMin = 3f;

		public float blinkIntervalMax = 5f;

		public float blinkDuration = 0.1f;

		[Range(0f, 1f)]
		public float doubleBlinkChance = 0.3f;

		private Coroutine _blink;

		private Transform _openEye;

		private Transform _closedEye;

		[Header("Pose pop")]
		[Tooltip("Part whose newly shown values pop out (empty = none)")]
		public string popPart = "Pose";

		[Tooltip("Value of the normal pose (no pop when going back to it)")]
		public string popSkipValue = "base";

		public float popDuration = 0.25f;

		[Tooltip("Size at the start of the pop and at its peak")]
		public float popFrom = 0.92f;

		public float popPeak = 1.05f;

		private void OnEnable()
		{
			if (!autoBlink)
			{
				return;
			}
			Transform t = base.transform;
			string closedName = blinkPart + "_" + closedValue;
			Transform closed = t.Find(closedName);
			if (closed != null)
			{
				_blink = StartCoroutine(BlinkLoop());
			}
		}

		private void OnDisable()
		{
			if (_blink != null)
			{
				StopCoroutine(_blink);
			}
			_blink = null;
			EndBlink();
		}

		private IEnumerator BlinkLoop()
		{
			while (true)
			{
				yield return new WaitForSeconds(UnityEngine.Random.Range(blinkIntervalMin, blinkIntervalMax));
				int count = ((UnityEngine.Random.value < doubleBlinkChance) ? 2 : 1);
				for (int i = 0; i < count; i++)
				{
					if (i > 0)
					{
						yield return new WaitForSeconds(0.1f);
					}
					if (!BeginBlink())
					{
						break;
					}
					yield return new WaitForSeconds(blinkDuration);
					EndBlink();
				}
			}
		}

		private bool BeginBlink()
		{
			string prefix = blinkPart + "_";
			Transform open = null;
			foreach (Transform child in base.transform)
			{
				if (child.name.StartsWith(prefix) && child.gameObject.activeSelf)
				{
					open = child;
					break;
				}
			}
			if (open == null)
			{
				return false;
			}
			string value = open.name.Substring(prefix.Length);
			string[] blocked = noBlink.Split(',', StringSplitOptions.None);
			for (int i = 0; i < blocked.Length; i++)
			{
				if (blocked[i].Trim() == value)
				{
					return false;
				}
			}
			Transform closed = base.transform.Find(prefix + closedValue);
			if (closed == null)
			{
				return false;
			}
			open.gameObject.SetActive(false);
			closed.gameObject.SetActive(true);
			_openEye = open;
			_closedEye = closed;
			return true;
		}

		private void EndBlink()
		{
			if (_openEye != null && _closedEye != null && _closedEye.gameObject.activeSelf)
			{
				_closedEye.gameObject.SetActive(false);
				_openEye.gameObject.SetActive(true);
			}
			_openEye = null;
			_closedEye = null;
		}

		public void SetFace(string spec)
		{
			if (string.IsNullOrEmpty(spec))
			{
				return;
			}
			EndBlink();
			string[] values = spec.Split('/', StringSplitOptions.None);
			for (int i = 0; i < parts.Length && i < values.Length; i++)
			{
				string value = values[i].Trim();
				if (value.Length != 0)
				{
					Show(parts[i], value);
				}
			}
		}

		private void Show(string part, string value)
		{
			string prefix = part + "_";
			if (value.Equals("off", StringComparison.OrdinalIgnoreCase) || value == "-")
			{
				Transform[] all = GetComponentsInChildren<Transform>(true);
				for (int i = 0; i < all.Length; i++)
				{
					Transform t = all[i];
					if (t != base.transform && t.name.StartsWith(prefix))
					{
						t.gameObject.SetActive(false);
					}
				}
				return;
			}
			Transform found = FindDeep(base.transform, prefix + value);
			if (found == null && value.Length > part.Length && value.StartsWith(part, StringComparison.OrdinalIgnoreCase))
			{
				found = FindDeep(base.transform, prefix + value.Substring(part.Length));
			}
			if (found != null)
			{
				bool wasActive = found.gameObject.activeSelf;
				Transform parent = found.parent;
				foreach (Transform sibling in parent)
				{
					if (sibling.name.StartsWith(prefix))
					{
						sibling.gameObject.SetActive(sibling == found);
					}
				}
				if (!wasActive && part == popPart && value != popSkipValue && isActiveAndEnabled)
				{
					RectTransform rt = found as RectTransform;
					if (rt != null)
					{
						StartCoroutine(Pop(rt));
					}
				}
				return;
			}
			string warning = "[StandingFace] " + base.name + " has no child \"" + prefix + value + "\"";
			Debug.LogWarning(warning);
		}

		private static Transform FindDeep(Transform root, string childName)
		{
			foreach (Transform child in root)
			{
				if (child.name == childName)
				{
					return child;
				}
				Transform found = FindDeep(child, childName);
				if (found != null)
				{
					return found;
				}
			}
			return null;
		}

		private IEnumerator Pop(RectTransform rt)
		{
			if (rt == null || popDuration <= 0f)
			{
				yield break;
			}
			// HYPOTHESIS: the blend arithmetic below was lost in the lift; see
			// the header notes for the preserved guards, phase split and fields.
			Vector3 baseScale = rt.localScale;
			Vector2 basePos = rt.anchoredPosition;
			Rect rect = rt.rect;
			Vector2 pivot = rt.pivot;
			float bottom = pivot.y * rect.height;
			float t = 0f;
			while (t < popDuration)
			{
				float u = t / popDuration;
				float scale;
				if (u < 0.4f)
				{
					float k = Mathf.Clamp01(u / 0.4f);
					scale = Mathf.Lerp(popFrom, popPeak, k);
				}
				else
				{
					float k = Mathf.Clamp01((u - 0.4f) / 0.6f);
					scale = Mathf.Lerp(popPeak, 1f, k);
				}
				rt.localScale = baseScale * scale;
				rt.anchoredPosition = basePos + new Vector2(0f, (scale - 1f) * bottom);
				yield return null;
				t += Time.unscaledDeltaTime;
			}
			rt.localScale = baseScale;
			rt.anchoredPosition = basePos;
		}
	}
}

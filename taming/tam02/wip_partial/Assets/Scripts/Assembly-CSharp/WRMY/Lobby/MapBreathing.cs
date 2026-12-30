using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	[DisallowMultipleComponent]
	public class MapBreathing : MonoBehaviour
	{
		[Tooltip("Total change of height: 0.01 = 1% (0.5% taller, 0.5% shorter)")]
		public float amplitude = 0.01f;

		[Tooltip("Seconds per breath")]
		public float period = 3.5f;

		[Tooltip("Child pictures that do not breathe (e.g. Dana's chair)")]
		public List<Graphic> exclude;

		private readonly List<BreathingMesh> _parts;

		private RectTransform _rt;

		private float _phase;

		private void Awake()
		{
			//IL_0122: Unknown result type (might be due to invalid IL or missing references)
			//IL_0127: Expected Obj, but got Unknown
			Transform transform = base.transform;
			if ((object)transform == null)
			{
				_rt = null;
			}
			else
			{
				bool flag = (object)transform.GetType() != typeof(RectTransform);
				Transform rt = null;
				if (!flag)
				{
					rt = transform;
				}
				_rt = (RectTransform)rt;
				if ((object)transform.GetType() == typeof(RectTransform))
				{
					goto IL_01b5;
				}
			}
			float value = UnityEngine.Random.value;
			_phase = value;
			Graphic[] componentsInChildren = GetComponentsInChildren<Graphic>(includeInactive: true);
			RectTransform rectTransform = null;
			RectTransform rectTransform2 = null;
			goto IL_01b5;
			IL_01b5:
			while ((nint)rectTransform2 < componentsInChildren.Length)
			{
				if (!((List<object>)(object)exclude).Contains((object)componentsInChildren[(object)rectTransform]))
				{
					BreathingMesh component = componentsInChildren[(object)rectTransform].GetComponent<BreathingMesh>();
					bool flag2 = component == null;
					bool flag3 = !flag2;
					BreathingMesh item = component;
					if (!flag3)
					{
						GameObject gameObject = componentsInChildren[(object)rectTransform].gameObject;
						BreathingMesh breathingMesh = gameObject.AddComponent<BreathingMesh>();
						item = breathingMesh;
					}
					_parts.Add(item);
				}
				rectTransform = (RectTransform)(rectTransform + 1);
				rectTransform2 = rectTransform;
			}
		}

		private void Update()
		{
			if (!(_rt != null) || !(0f < period))
			{
				return;
			}
			float time = Time.time;
			float num = time / period;
			float num2 = num + _phase;
			float num3 = num2 * (float)Math.PI;
			float num4 = num3 + num3;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
			float num5 = amplitude * 0.5f;
			float num6 = num4 * num5;
			float factor = num6 + 1f;
			Rect rect = _rt.rect;
			List<BreathingMesh> parts = _parts;
			int num7 = 0;
			float bottom = default;
			for (int num8 = 0; num8 < parts._size; num8 = num7)
			{
				BreathingMesh breathingMesh = _parts[num7];
				if (breathingMesh != null)
				{
					BreathingMesh breathingMesh2 = _parts[num7];
					breathingMesh2.Set(_rt, bottom, factor);
				}
				parts = _parts;
				num7++;
			}
		}

		private void OnDisable()
		{
			List<BreathingMesh> parts = _parts;
			int num = 0;
			for (int num2 = 0; num2 < parts._size; num2 = num)
			{
				BreathingMesh breathingMesh = _parts[num];
				if (breathingMesh != null)
				{
					BreathingMesh breathingMesh2 = _parts[num];
					breathingMesh2.Set(_rt, 0f, 1f);
				}
				parts = _parts;
				num++;
			}
		}

		public MapBreathing()
		{
			List<Graphic> list = new List<Graphic>();
			exclude = list;
			_parts = new List<BreathingMesh>();
		}
	}
}

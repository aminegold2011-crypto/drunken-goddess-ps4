using System;
using System.Collections.Generic;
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
			_rt = base.transform as RectTransform;
			_phase = UnityEngine.Random.value;
			Graphic[] componentsInChildren = GetComponentsInChildren<Graphic>(includeInactive: true);
			for (int i = 0; i < componentsInChildren.Length; i++)
			{
				Graphic graphic = componentsInChildren[i];
				if (!exclude.Contains(graphic))
				{
					BreathingMesh component = graphic.GetComponent<BreathingMesh>();
					if (component == null)
					{
						component = graphic.gameObject.AddComponent<BreathingMesh>();
					}
					_parts.Add(component);
				}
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
			float num5 = Mathf.Sin(num4);
			float num6 = amplitude * 0.5f;
			float factor = num5 * num6 + 1f;
			float bottom = _rt.rect.yMin;
			for (int i = 0; i < _parts.Count; i++)
			{
				BreathingMesh breathingMesh = _parts[i];
				if (breathingMesh != null)
				{
					breathingMesh.Set(_rt, bottom, factor);
				}
			}
		}

		private void OnDisable()
		{
			for (int i = 0; i < _parts.Count; i++)
			{
				BreathingMesh breathingMesh = _parts[i];
				if (breathingMesh != null)
				{
					breathingMesh.Set(_rt, 0f, 1f);
				}
			}
		}

		public MapBreathing()
		{
			exclude = new List<Graphic>();
			_parts = new List<BreathingMesh>();
		}
	}
}

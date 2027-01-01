// tam23 audit annotation (HYPOTHESIS): a53 independent uninit-read-local scan of lifted
// FaceZoom.il found 4 methods / 8 locals read without stores: _003CMove_003Ed__16::MoveNext
// locals 13 (object), 19 (Vector2), 34 (Vector3); _003CZoomOut_003Ed__15::MoveNext locals 12
// (Vector2), 15 (object); ZoomIn locals 23 (object), 25 (Vector2); Move local 4 (object).
// The candidate restores the lost Vector2/Vector3/object operands (SmoothStep/Lerp positions,
// savedPosition/savedScale, zoomPosition and Vector3.one*zoomScale); these restorations are
// HYPOTHESIS (Cpp2IL IL loss), not directly observed in IL.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;

public class FaceZoom : MonoBehaviour
{
	[Serializable]
	public class PoseZoom
	{
		[Tooltip("Pose name: 1, 2-1, 2-2, 3")]
		public string pose;

		public RectTransform target;

		[Tooltip("Normal position / scale (filled automatically; used by Restore Rest and Save Current As Zoom)")]
		public Vector2 restPosition;

		public float restScale = 1f;

		[Tooltip("Position / scale while zoomed on her face")]
		public Vector2 zoomPosition;

		public float zoomScale = 1.5f;
	}

	[CompilerGenerated]
	private sealed class _003CMove_003Ed__16 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public RectTransform target;

		public float duration;

		public Vector2 position;

		public Vector3 scale;

		private Vector2 _003CfromPosition_003E5__2;

		private Vector3 _003CfromScale_003E5__3;

		private float _003Ct_003E5__4;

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
		public _003CMove_003Ed__16(int _003C_003E1__state)
		{
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		// HYPOTHESIS (tam23 annotation): lifted MoveNext reads locals 13 (object), 19 (Vector2) and 34 (Vector3) uninitialised; the SmoothStep/Lerp start/target operands are restored from the iterator fields.
		private bool MoveNext()
		{
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003CfromPosition_003E5__2 = target.anchoredPosition;
				_003CfromScale_003E5__3 = target.localScale;
				_003Ct_003E5__4 = 0f;
			}
			else if (_003C_003E1__state != 1)
			{
				return false;
			}
			else
			{
				_003C_003E1__state = -1;
				_003Ct_003E5__4 += Time.deltaTime;
			}
			if (_003Ct_003E5__4 < duration)
			{
				float t = Mathf.SmoothStep(0f, 1f, _003Ct_003E5__4 / duration);
				target.anchoredPosition = Vector2.Lerp(_003CfromPosition_003E5__2, position, t);
				target.localScale = Vector3.Lerp(_003CfromScale_003E5__3, scale, t);
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			target.anchoredPosition = position;
			target.localScale = scale;
			return false;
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

	[CompilerGenerated]
	private sealed class _003CZoomOut_003Ed__15 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public FaceZoom _003C_003E4__this;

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
		public _003CZoomOut_003Ed__15(int _003C_003E1__state)
		{
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		// HYPOTHESIS (tam23 annotation): lifted ZoomOut MoveNext reads locals 12 (Vector2) and 15 (object) uninitialised; restored from _003C_003E4__this.savedPosition/savedScale and the Move(...) call.
		private bool MoveNext()
		{
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if (_003C_003E4__this.zoomRoutine != null)
				{
					_003C_003E4__this.StopCoroutine(_003C_003E4__this.zoomRoutine);
				}
				if (_003C_003E4__this.zoomed != null && _003C_003E4__this.zoomed.target != null)
				{
					_003C_003E2__current = Move(_003C_003E4__this.zoomed.target, _003C_003E4__this.savedPosition, _003C_003E4__this.savedScale, _003C_003E4__this.zoomOutDuration);
					_003C_003E1__state = 1;
					return true;
				}
				return false;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			return false;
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

	[SerializeField]
	private PoseZoom[] poses = new PoseZoom[0];

	[Tooltip("Seconds to zoom in")]
	[SerializeField]
	private float zoomInDuration = 0.8f;

	[Tooltip("Seconds to zoom back out")]
	[SerializeField]
	private float zoomOutDuration = 0.25f;

	private PoseZoom zoomed;

	private Vector2 savedPosition;

	private Vector3 savedScale;

	private Coroutine zoomRoutine;

	public static FaceZoom Instance { get; private set; }

	private void Awake()
	{
		Instance = this;
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	// HYPOTHESIS (tam23 annotation): lifted IL reads locals 23 (object) and 25 (Vector2) uninitialised; restored as poseZoom.zoomPosition and Vector3.one * poseZoom.zoomScale.
	public void ZoomIn()
	{
		BodyPoseController bodyPoseController = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
		if (!(bodyPoseController != null))
		{
			return;
		}
		string currentPosePath = bodyPoseController.CurrentPosePath;
		PoseZoom poseZoom = Find(currentPosePath);
		if (poseZoom == null || !(poseZoom.target != null))
		{
			return;
		}
		if (zoomRoutine != null)
		{
			StopCoroutine(zoomRoutine);
		}
		if (zoomed != null && zoomed.target != null)
		{
			zoomed.target.anchoredPosition = savedPosition;
			zoomed.target.localScale = savedScale;
		}
		zoomed = poseZoom;
		savedPosition = poseZoom.target.anchoredPosition;
		savedScale = poseZoom.target.localScale;
		IEnumerator routine = Move(poseZoom.target, poseZoom.zoomPosition, Vector3.one * poseZoom.zoomScale, zoomInDuration);
		zoomRoutine = StartCoroutine(routine);
	}

	[IteratorStateMachine(typeof(_003CZoomOut_003Ed__15))]
	public IEnumerator ZoomOut()
	{
		_003CZoomOut_003Ed__15 obj = new _003CZoomOut_003Ed__15(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CMove_003Ed__16))]
	// HYPOTHESIS (tam23 annotation): lifted IL reads local 4 (object) uninitialised; restored as the iterator factory's new _003CMove_003Ed__16(0).
	private static IEnumerator Move(RectTransform target, Vector2 position, Vector3 scale, float duration)
	{
		_003CMove_003Ed__16 obj = new _003CMove_003Ed__16(0);
		obj._003C_003E1__state = 0;
		obj.target = target;
		obj.position = position;
		obj.scale = scale;
		obj.duration = duration;
		return obj;
	}

	private PoseZoom Find(string pose)
	{
		PoseZoom[] array = poses;
		for (int i = 0; i < array.Length; i++)
		{
			PoseZoom poseZoom = array[i];
			if (array[i] != null && !(poseZoom.pose != pose))
			{
				return array[i];
			}
		}
		return null;
	}
}

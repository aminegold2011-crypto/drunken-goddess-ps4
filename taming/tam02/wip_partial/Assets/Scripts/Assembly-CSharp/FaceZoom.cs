using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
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
			//IL_00f6: Expected I4, but got I8
			//IL_02b7: Expected I4, but got Obj
			//IL_00ab: Expected VT, but got F4
			//IL_0187: Expected F4, but got I4
			//IL_0296: Expected VT, but got Ref
			//IL_0215: Expected VT, but got Ref
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)target != null)
				{
					Vector2 anchoredPosition = target.anchoredPosition;
					_003CfromPosition_003E5__2 = anchoredPosition;
					if ((object)target != null)
					{
						Vector3 localScale = target.localScale;
						_003CfromScale_003E5__3 = (Vector3)localScale.x;
						_ = localScale.z;
						_003Ct_003E5__4 = 0f;
						goto IL_02b7;
					}
				}
				goto IL_02a9;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_029b;
			}
			_003C_003E1__state = -1;
			float deltaTime = Time.deltaTime;
			float num = deltaTime + _003Ct_003E5__4;
			_003Ct_003E5__4 = num;
			goto IL_02b7;
			IL_029b:
			return false;
			IL_02a9:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_02b7:
			Vector2 anchoredPosition2 = default;
			Vector3 vector = default;
			if (duration > _003Ct_003E5__4)
			{
				float num2 = _003Ct_003E5__4 / duration;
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
				float num3 = num2 * -2f;
				float num4 = num2 * 3f;
				float num5 = num3 * num2;
				float num6 = num4 * num2;
				float num7 = num5 * num2;
				float num8 = num7 + num6;
				float num9 = 1f - num8;
				float num10 = num9 * 0f;
				float num11 = num10 + num8;
				if (0f > num11 || !(num11 > 1f))
				{
				}
				if ((object)target != null)
				{
					target.anchoredPosition = anchoredPosition2;
					if (0f > num11 || num11 > 1f)
					{
					}
					if ((object)target != null)
					{
						target.localScale = (Vector3)(&vector);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
			}
			else if ((object)target != null)
			{
				target.anchoredPosition = anchoredPosition2;
				if ((object)target != null)
				{
					target.localScale = (Vector3)(&vector);
					goto IL_029b;
				}
			}
			goto IL_02a9;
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
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private unsafe bool MoveNext()
		{
			//IL_0014: Expected I4, but got I8
			//IL_01a9: Expected I4, but got I8
			//IL_01bc: Expected I4, but got Obj
			//IL_006f: Expected Obj, but got I
			//IL_00af: Expected Obj, but got I
			//IL_00c6: Expected Obj, but got I
			//IL_00e8: Expected Obj, but got I
			//IL_0138: Expected F4, but got I
			//IL_0138: Expected VT, but got Ref
			//IL_0138: Expected Obj, but got I
			MonoBehaviour monoBehaviour = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rdi_v1 (UnityEngine.MonoBehaviour)+50]");
					if ((nint)0 != 0)
					{
						FaceZoom faceZoom = _003C_003E4__this;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rdi_v1 (UnityEngine.MonoBehaviour)+50]");
						faceZoom.StopCoroutine((Coroutine)0);
					}
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rdi_v1 (UnityEngine.MonoBehaviour)+30]");
					if ((nint)0 != 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rdi_v1 (UnityEngine.MonoBehaviour)+30]");
						object obj = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v205 @ rax_v12+18]");
						if ((UnityEngine.Object)0 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rdi_v1 (UnityEngine.MonoBehaviour)+30]");
							object obj2 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rdi_v1 (UnityEngine.MonoBehaviour)+30]");
							if ((nint)0 != 0)
							{
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v78 @ rbx_v6+18]");
								nint num = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rdi_v1 (UnityEngine.MonoBehaviour)+2C]");
								Vector2 position = default;
								object obj3 = default;
								IEnumerator enumerator = Move((RectTransform)num, position, (Vector3)(&obj3), 0f);
								_003C_003E2__current = enumerator;
								_003C_003E1__state = 1;
								return true;
							}
							goto IL_01ae;
						}
					}
					_ = 0;
					return false;
				}
				goto IL_01ae;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
			}
			return false;
			IL_01ae:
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

	public unsafe void ZoomIn()
	{
		//IL_005a: Expected Obj, but got I4
		//IL_0065: Expected Obj, but got I4
		//IL_00f0: Unknown result type (might be due to invalid IL or missing references)
		//IL_00f5: Expected Obj, but got Unknown
		//IL_0263: Expected VT, but got F4
		//IL_0289: Expected VT, but got Ref
		//IL_01fe: Expected VT, but got Ref
		BodyPoseController bodyPoseController = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>();
		if (!(bodyPoseController != null))
		{
			return;
		}
		string currentPosePath = bodyPoseController.CurrentPosePath;
		PoseZoom[] array = poses;
		object obj = 0;
		object obj2 = 0;
		PoseZoom poseZoom;
		while (true)
		{
			if ((nint)obj2 < array.Length)
			{
				poseZoom = array[obj];
				if (array[obj] != null && !(poseZoom.pose != currentPosePath))
				{
					break;
				}
				obj++;
				obj2 = obj;
				continue;
			}
			poseZoom = null;
			break;
		}
		if (poseZoom == null || !(poseZoom.target != null))
		{
			return;
		}
		if (zoomRoutine != null)
		{
			StopCoroutine(zoomRoutine);
		}
		Vector2 vector = default;
		Vector3 vector2 = default;
		if (zoomed != null)
		{
			PoseZoom poseZoom2 = zoomed;
			if (poseZoom2.target != null)
			{
				PoseZoom poseZoom3 = zoomed;
				poseZoom3.target.anchoredPosition = vector;
				PoseZoom poseZoom4 = zoomed;
				poseZoom4.target.localScale = (Vector3)(&vector2);
				vector2 = savedScale;
			}
		}
		zoomed = poseZoom;
		Vector2 anchoredPosition = poseZoom.target.anchoredPosition;
		savedPosition = anchoredPosition;
		Vector3 localScale = poseZoom.target.localScale;
		savedScale = (Vector3)localScale.x;
		_ = localScale.z;
		IEnumerator routine = Move(poseZoom.target, vector, (Vector3)(&vector2), zoomInDuration);
		Coroutine coroutine = StartCoroutine(routine);
		zoomRoutine = coroutine;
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
	private static IEnumerator Move(RectTransform target, Vector2 position, Vector3 scale, float duration)
	{
		//IL_0024: Expected VT, but got F4
		_003CMove_003Ed__16 obj = new _003CMove_003Ed__16(0);
		obj._003C_003E1__state = 0;
		obj.target = target;
		obj.position = position;
		obj.scale = (Vector3)scale.x;
		_ = scale.z;
		obj.duration = duration;
		return obj;
	}

	private PoseZoom Find(string pose)
	{
		//IL_0018: Expected Obj, but got I4
		//IL_0021: Expected Obj, but got I4
		//IL_00ac: Unknown result type (might be due to invalid IL or missing references)
		//IL_00b1: Expected Obj, but got Unknown
		PoseZoom[] array = poses;
		object obj = 0;
		object obj2 = 0;
		while (true)
		{
			if ((nint)obj < array.Length)
			{
				if ((nint)obj2 >= array.Length)
				{
					break;
				}
				PoseZoom poseZoom = array[obj2];
				if (array[obj2] == null || poseZoom.pose != pose)
				{
					obj2++;
					obj = obj2;
					continue;
				}
				return array[obj2];
			}
			return null;
		}
		return (PoseZoom)(object)new IndexOutOfRangeException();
	}
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using TMPro;
using UnityEngine;

public class EnvMapAnimator : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CStart_003Ed__4 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public EnvMapAnimator _003C_003E4__this;

		private Matrix4x4 _003Cmatrix_003E5__2;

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
		public _003CStart_003Ed__4(int _003C_003E1__state)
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
			//IL_0042: Expected I4, but got I8
			//IL_004d: Expected VT, but got I4
			//IL_0095: Expected I4, but got I8
			//IL_010b: Expected I4, but got Obj
			//IL_00ba: Expected VT, but got Ref
			//IL_0142: Unknown result type (might be due to invalid IL or missing references)
			//IL_0147: Expected VT, but got Unknown
			//IL_015c: Expected VT, but got Ref
			//IL_015c: Expected VT, but got Ref
			//IL_015c: Expected VT, but got Ref
			//IL_015c: Expected Ref, but got VT
			//IL_00da: Expected VT, but got Ref
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A74F5]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			EnvMapAnimator envMapAnimator = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Cmatrix_003E5__2 = (Matrix4x4)0;
				_ = 0;
				_ = 0;
				_ = 0;
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					return false;
				}
				_003C_003E1__state = -1;
			}
			float time = Time.time;
			if ((object)_003C_003E4__this != null)
			{
				float time2 = Time.time;
				float time3 = Time.time;
				object obj = default;
				Quaternion quaternion = Quaternion.Euler((Vector3)(&obj));
				Matrix4x4 matrix4x = (Matrix4x4)(this + 40);
				object obj2 = default;
				object obj3 = default;
				((Matrix4x4*)matrix4x)->SetTRS((Vector3)(&obj2), (Quaternion)(&obj3), (Vector3)(&obj));
				if ((object)envMapAnimator.m_material != null)
				{
					object obj4 = default;
					envMapAnimator.m_material.SetMatrix("_EnvMatrix", (Matrix4x4)(&obj4));
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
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

	public Vector3 RotationSpeeds;

	private TMP_Text m_textMeshPro;

	private Material m_material;

	private void Awake()
	{
		TMP_Text component = GetComponent<TMP_Text>();
		m_textMeshPro = component;
		Material fontSharedMaterial = m_textMeshPro.fontSharedMaterial;
		m_material = fontSharedMaterial;
	}

	[IteratorStateMachine(typeof(_003CStart_003Ed__4))]
	private IEnumerator Start()
	{
		_003CStart_003Ed__4 obj = new _003CStart_003Ed__4(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}
}

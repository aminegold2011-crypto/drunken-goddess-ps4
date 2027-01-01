using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using TMPro;
using UnityEngine;

public class EnvMapAnimator : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CStart_003Ed__4 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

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
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			int num = _003C_003E1__state;
			if (num == 0)
			{
				_003C_003E1__state = -1;
				_003Cmatrix_003E5__2 = default(Matrix4x4);
			}
			else if (num != 1)
			{
				return false;
			}
			else
			{
				_003C_003E1__state = -1;
			}
			_003Cmatrix_003E5__2.SetTRS(Vector3.zero, Quaternion.Euler(Time.time * _003C_003E4__this.RotationSpeeds.x, Time.time * _003C_003E4__this.RotationSpeeds.y, Time.time * _003C_003E4__this.RotationSpeeds.z), Vector3.one);
			_003C_003E4__this.m_material.SetMatrix("_EnvMatrix", _003Cmatrix_003E5__2);
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
		}

		bool IEnumerator.MoveNext()
		{
			return this.MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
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
		obj._003C_003E4__this = this;
		return obj;
	}
}

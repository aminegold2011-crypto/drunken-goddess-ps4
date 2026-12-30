using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace Reception.Utils
{
	public class PingPongLoop
	{
		[CompilerGenerated]
		private sealed class _003CLoop_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameObject a;

			public GameObject b;

			public float interval;

			private bool _003CaOn_003E5__2;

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
			public _003CLoop_003Ed__7(int _003C_003E1__state)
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
				bool flag;
				if (_003C_003E1__state == 0)
				{
					flag = true;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					bool flag2 = !_003CaOn_003E5__2;
					flag = flag2;
				}
				_003C_003E1__state = -1;
				_003CaOn_003E5__2 = flag;
				if (a != null)
				{
					if ((object)a == null)
					{
						goto IL_0159;
					}
					a.SetActive(_003CaOn_003E5__2);
				}
				if (b != null)
				{
					if ((object)b == null)
					{
						goto IL_0159;
					}
					bool active = !_003CaOn_003E5__2;
					b.SetActive(active);
				}
				WaitForSeconds waitForSeconds = new WaitForSeconds(interval);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				return true;
				IL_0159:
				throw new NullReferenceException();
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				throw new NotSupportedException();
			}
		}

		private MonoBehaviour host;

		private Coroutine running;

		public bool IsRunning
		{
			get
			{
				return running != null;
			}
		}

		public PingPongLoop(MonoBehaviour host)
		{
			this.host = host;
		}

		public void Start(GameObject a, GameObject b, float interval)
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
			_003CLoop_003Ed__7 obj = new _003CLoop_003Ed__7(0);
			obj._003C_003E1__state = 0;
			obj.a = a;
			obj.b = b;
			obj.interval = interval;
			Coroutine coroutine = host.StartCoroutine(obj);
			running = coroutine;
		}

		public void Stop()
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
		}

		[IteratorStateMachine(typeof(_003CLoop_003Ed__7))]
		private IEnumerator Loop(GameObject a, GameObject b, float interval)
		{
			_003CLoop_003Ed__7 obj = new _003CLoop_003Ed__7(0);
			obj._003C_003E1__state = 0;
			obj.a = a;
			obj.b = b;
			obj.interval = interval;
			return obj;
		}
	}
}

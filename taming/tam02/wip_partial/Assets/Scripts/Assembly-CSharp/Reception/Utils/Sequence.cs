using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

namespace Reception.Utils
{
	public class Sequence
	{
		[CompilerGenerated]
		private sealed class _003CDoStep_003Ed__19 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Action action;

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
			public _003CDoStep_003Ed__19(int _003C_003E1__state)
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
				//IL_0031: Expected I4, but got I8
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					Action action = this.action;
					if (this.action != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v12.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
				}
				return false;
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
		private sealed class _003CRun_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Sequence _003C_003E4__this;

			private int _003Ci_003E5__2;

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
			public _003CRun_003Ed__17(int _003C_003E1__state)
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
				//IL_01af: Expected I4, but got I8
				//IL_0174: Expected I4, but got Obj
				Sequence sequence = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003Ci_003E5__2 = 0;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					int num = _003Ci_003E5__2 + 1;
					_003Ci_003E5__2 = num;
				}
				_003C_003E1__state = -1;
				if (_003C_003E4__this != null)
				{
					List<Func<IEnumerator>> steps = sequence.steps;
					if (sequence.steps != null)
					{
						if (_003Ci_003E5__2 >= steps._size)
						{
							sequence.running = null;
							sequence.IsFinished = true;
							return false;
						}
						Func<IEnumerator> func = sequence.steps[_003Ci_003E5__2];
						if (func != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v102.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							if ((object)sequence.host != null)
							{
								IEnumerator routine = default;
								Coroutine coroutine = sequence.host.StartCoroutine(routine);
								_003C_003E2__current = coroutine;
								_003C_003E1__state = 1;
								return true;
							}
						}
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

		[CompilerGenerated]
		private sealed class _003CWaitStep_003Ed__18 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public float seconds;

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
			public _003CWaitStep_003Ed__18(int _003C_003E1__state)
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
				//IL_0014: Expected I4, but got I8
				//IL_0075: Expected I4, but got I8
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					WaitForSeconds waitForSeconds = new WaitForSeconds(seconds);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
				}
				return false;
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
		private sealed class _003CWaitUntilStep_003Ed__20 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Func<bool> condition;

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
			public _003CWaitUntilStep_003Ed__20(int _003C_003E1__state)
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
				//IL_002e: Expected I4, but got I8
				//IL_00ad: Expected I4, but got Obj
				if (_003C_003E1__state <= 1)
				{
					_003C_003E1__state = -1;
					Func<bool> func = condition;
					if (condition == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v17 @ rcx_v2 (System.Func`1<System.Boolean>)+18] (should have been resolved before IL gen)");
					object obj = default;
					if (obj == null)
					{
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				return false;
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

		private MonoBehaviour host;

		private List<Func<IEnumerator>> steps;

		private Coroutine running;

		public bool IsRunning
		{
			get
			{
				bool flag = (nint)running < 0;
				bool flag2 = running == null;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
		}

		public bool IsFinished { get; private set; }

		public Sequence(MonoBehaviour host)
		{
			List<Func<IEnumerator>> list = new List<Func<IEnumerator>>();
			steps = list;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			this.host = host;
		}

		public Sequence Wait(float seconds)
		{
			List<object> list = (List<object>)(object)steps;
			Func<IEnumerator> func = () => (IEnumerator)((this == null) ? ((object)new NullReferenceException()) : ((object)new _003CWaitStep_003Ed__18(0)
			{
				seconds = seconds,
				_003C_003E1__state = 0
			}));
			int version = list._version + 1;
			list._version = version;
			object[] items = list._items;
			if (list._size >= items.Length)
			{
				list.AddWithResize((object)func);
			}
			else
			{
				int size = list._size + 1;
				list._size = size;
				if (list._size >= items.Length)
				{
					return (Sequence)(object)new IndexOutOfRangeException();
				}
				int num = default;
				items[num] = func;
			}
			return this;
		}

		public Sequence WaitRandom(float min, float max)
		{
			List<object> list = (List<object>)(object)steps;
			Func<IEnumerator> func = () =>
			{
				float seconds = UnityEngine.Random.Range(min, max);
				return (IEnumerator)((this == null) ? ((object)new NullReferenceException()) : ((object)new _003CWaitStep_003Ed__18(0)
				{
					seconds = seconds,
					_003C_003E1__state = 0
				}));
			};
			int version = list._version + 1;
			list._version = version;
			object[] items = list._items;
			if (list._size >= items.Length)
			{
				list.AddWithResize((object)func);
			}
			else
			{
				int size = list._size + 1;
				list._size = size;
				if (list._size >= items.Length)
				{
					return (Sequence)(object)new IndexOutOfRangeException();
				}
				int num = default;
				items[num] = func;
			}
			return this;
		}

		public Sequence Do(Action action)
		{
			List<object> list = (List<object>)(object)steps;
			Func<IEnumerator> func = () => (IEnumerator)((this != null) ? ((object)new _003CDoStep_003Ed__19(0)
			{
				_003C_003E1__state = 0,
				action = action
			}) : ((object)new NullReferenceException()));
			int version = list._version + 1;
			list._version = version;
			object[] items = list._items;
			if (list._size >= items.Length)
			{
				list.AddWithResize((object)func);
			}
			else
			{
				int size = list._size + 1;
				list._size = size;
				if (list._size >= items.Length)
				{
					return (Sequence)(object)new IndexOutOfRangeException();
				}
				int num = default;
				items[num] = func;
			}
			return this;
		}

		public Sequence WaitUntil(Func<bool> condition)
		{
			List<object> list = (List<object>)(object)steps;
			Func<IEnumerator> func = () => (IEnumerator)((this != null) ? ((object)new _003CWaitUntilStep_003Ed__20(0)
			{
				_003C_003E1__state = 0,
				condition = condition
			}) : ((object)new NullReferenceException()));
			int version = list._version + 1;
			list._version = version;
			object[] items = list._items;
			if (list._size >= items.Length)
			{
				list.AddWithResize((object)func);
			}
			else
			{
				int size = list._size + 1;
				list._size = size;
				if (list._size >= items.Length)
				{
					return (Sequence)(object)new IndexOutOfRangeException();
				}
				int num = default;
				items[num] = func;
			}
			return this;
		}

		public Sequence Yield(Func<IEnumerator> coroutineFactory)
		{
			List<object> list = (List<object>)(object)steps;
			int version = list._version + 1;
			list._version = version;
			object[] items = list._items;
			if (list._size >= items.Length)
			{
				list.AddWithResize((object)coroutineFactory);
				return this;
			}
			int size = list._size + 1;
			list._size = size;
			if (list._size < items.Length)
			{
				int num = default;
				items[num] = coroutineFactory;
				return this;
			}
			return (Sequence)(object)new IndexOutOfRangeException();
		}

		public Sequence Start()
		{
			if (running == null)
			{
				IsFinished = false;
				_003CRun_003Ed__17 obj = new _003CRun_003Ed__17(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				if ((object)host != null)
				{
					Coroutine coroutine = host.StartCoroutine(obj);
					running = coroutine;
					return this;
				}
				return (Sequence)(object)new NullReferenceException();
			}
			return this;
		}

		public void Stop()
		{
			if (running != null)
			{
				host.StopCoroutine(running);
				running = null;
			}
		}

		[IteratorStateMachine(typeof(_003CRun_003Ed__17))]
		private IEnumerator Run()
		{
			_003CRun_003Ed__17 obj = new _003CRun_003Ed__17(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CWaitStep_003Ed__18))]
		private IEnumerator WaitStep(float seconds)
		{
			_003CWaitStep_003Ed__18 obj = new _003CWaitStep_003Ed__18(0);
			obj.seconds = seconds;
			obj._003C_003E1__state = 0;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CDoStep_003Ed__19))]
		private IEnumerator DoStep(Action action)
		{
			_003CDoStep_003Ed__19 obj = new _003CDoStep_003Ed__19(0);
			obj._003C_003E1__state = 0;
			obj.action = action;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CWaitUntilStep_003Ed__20))]
		private IEnumerator WaitUntilStep(Func<bool> condition)
		{
			_003CWaitUntilStep_003Ed__20 obj = new _003CWaitUntilStep_003Ed__20(0);
			obj._003C_003E1__state = 0;
			obj.condition = condition;
			return obj;
		}

		public static Sequence Run(MonoBehaviour host, Action<Sequence> setup)
		{
			Sequence sequence = new Sequence(host);
			if (setup != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: setup.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				if (sequence != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 63 Invalid \"Jump target not found in method: 0x180427720\"");
				}
			}
			return (Sequence)(object)new NullReferenceException();
		}
	}
}

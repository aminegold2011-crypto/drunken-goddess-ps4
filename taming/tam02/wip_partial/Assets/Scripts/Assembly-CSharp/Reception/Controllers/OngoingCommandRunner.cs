using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Data;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace Reception.Controllers
{
	public class OngoingCommandRunner : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CRunCoroutine_003Ed__16 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Action onTick;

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
			public _003CRunCoroutine_003Ed__16(int _003C_003E1__state)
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
				//IL_0054: Expected I4, but got I8
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					Action action = onTick;
					_003C_003E1__state = -1;
					if (onTick != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v56.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
				}
				WaitForSeconds waitForSeconds = new WaitForSeconds(5f);
				_003C_003E2__current = waitForSeconds;
				_003C_003E1__state = 1;
				return true;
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

		private const float REAL_SECONDS_PER_TICK = 5f;

		private const float GAME_SECONDS_PER_TICK = 10f;

		private Coroutine runningCoroutine;

		public static OngoingCommandRunner Instance { get; private set; }

		public string CurrentCommandId { get; private set; }

		public bool IsRunning
		{
			get
			{
				bool flag = (nint)runningCoroutine < 0;
				bool flag2 = runningCoroutine == null;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				return flag4 & flag3;
			}
		}

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				GameObject obj = gameObject;
				UnityEngine.Object.Destroy(obj);
			}
			else
			{
				Instance = this;
			}
		}

		public void StartOngoing(string commandId, Action onTick)
		{
			if ((nint)runningCoroutine <= 0)
			{
				CurrentCommandId = commandId;
				_003CRunCoroutine_003Ed__16 obj = new _003CRunCoroutine_003Ed__16(0);
				obj._003C_003E1__state = 0;
				obj.onTick = onTick;
				Coroutine coroutine = StartCoroutine(obj);
				runningCoroutine = coroutine;
				GameStateManager gameStateManager = GameStateManager.Instance;
				if ((object)GameStateManager.Instance != null)
				{
					GameState gameState = gameStateManager.State;
					if (gameStateManager.State != null)
					{
						gameState.ongoingCommandId = commandId;
					}
				}
			}
			else
			{
				string message = "[OngoingCommandRunner] already running: " + CurrentCommandId;
				Debug.LogWarning(message);
			}
		}

		public void Stop()
		{
			if ((nint)runningCoroutine <= 0)
			{
				return;
			}
			StopCoroutine(runningCoroutine);
			runningCoroutine = null;
			CurrentCommandId = null;
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				if (gameStateManager.State != null)
				{
					gameState.ongoingCommandId = null;
				}
			}
		}

		[IteratorStateMachine(typeof(_003CRunCoroutine_003Ed__16))]
		private IEnumerator RunCoroutine(Action onTick)
		{
			_003CRunCoroutine_003Ed__16 obj = new _003CRunCoroutine_003Ed__16(0);
			obj._003C_003E1__state = 0;
			obj.onTick = onTick;
			return obj;
		}
	}
}

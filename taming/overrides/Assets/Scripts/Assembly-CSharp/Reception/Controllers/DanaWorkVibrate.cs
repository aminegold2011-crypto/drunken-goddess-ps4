using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using DG.Tweening;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public class DanaWorkVibrate : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CVibrateLoop_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaWorkVibrate _003C_003E4__this;

			private Transform _003Crt_003E5__2;

			private Vector3 _003CoriginalPos_003E5__3;

			private int _003Ci_003E5__4;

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
			public _003CVibrateLoop_003Ed__7(int _003C_003E1__state)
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
				if (num == 0 || num == 1)
				{
					_003C_003E1__state = -1;
					goto IL_find;
				}
				if (num == 2)
				{
					_003C_003E1__state = -1;
					_003Ci_003E5__4++;
					goto IL_loop;
				}
				if (num == 3)
				{
					_003C_003E1__state = -1;
					_003Crt_003E5__2 = null;
					_003CoriginalPos_003E5__3 = default(Vector3);
					goto IL_find;
				}
				if (num == 4)
				{
					_003C_003E1__state = -1;
					if (_003Crt_003E5__2 == null)
					{
						throw new NullReferenceException();
					}
					_003Crt_003E5__2.localPosition = _003CoriginalPos_003E5__3;
					_003C_003E2__current = new WaitForSeconds(0.35f);
					_003C_003E1__state = 3;
					return true;
				}
				return false;

			IL_find:
				if (_003C_003E4__this == null)
				{
					throw new NullReferenceException();
				}
				GameObject gameObject = _003C_003E4__this.FindActiveArmGameObject();
				if ((object)gameObject == null)
				{
					_003C_003E2__current = new WaitForSeconds(0.5f);
					_003C_003E1__state = 1;
					return true;
				}
				Transform transform = gameObject.transform;
				_003Crt_003E5__2 = transform;
				if (_003Crt_003E5__2 == null)
				{
					throw new NullReferenceException();
				}
				_003CoriginalPos_003E5__3 = _003Crt_003E5__2.localPosition;
				_003Ci_003E5__4 = 0;

			IL_loop:
				if (_003Ci_003E5__4 < 2)
				{
					if (_003Crt_003E5__2 == null)
					{
						throw new NullReferenceException();
					}
					Tweener tweener = _003Crt_003E5__2.DOShakePosition(0.15f, new Vector3(0.02f, 0.02f, 0f), 2, 45f, false, true, ShakeRandomnessMode.Full);
					_003C_003E2__current = tweener.WaitForCompletion();
					_003C_003E1__state = 2;
					return true;
				}
				_003C_003E2__current = new WaitForSeconds(5f);
				_003C_003E1__state = 4;
				return true;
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

		private Coroutine running;

		public static DanaWorkVibrate Instance { get; private set; }

		private void Awake()
		{
			if (Instance != null && Instance != this)
			{
				UnityEngine.Object.Destroy(base.gameObject);
			}
			else
			{
				Instance = this;
			}
		}

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)gameStateManager == null)
			{
				return;
			}
			GameState state = gameStateManager.State;
			if ((object)state == null)
			{
				return;
			}
			bool flag = state.isWorkFocused && state.currentDanaPose != DanaPose.C && !state.isCoveringBoobs && !state.isCoveringAss && !state.isCoveringManko && !state.isDisturbed && !state.isOrgasming && !state.isAfterOrgasm && !state.vibeMeltdown;
			if (flag)
			{
				if (running == null)
				{
					running = StartCoroutine(VibrateLoop());
				}
			}
			else if (running != null)
			{
				StopCoroutine(running);
				running = null;
			}
		}

		[IteratorStateMachine(typeof(_003CVibrateLoop_003Ed__7))]
		private IEnumerator VibrateLoop()
		{
			_003CVibrateLoop_003Ed__7 obj = new _003CVibrateLoop_003Ed__7(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		private GameObject FindActiveArmGameObject()
		{
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if ((object)danaController == null)
			{
				return null;
			}
			DanaPoseState danaPoseState = danaController.State;
			if (danaPoseState == null || danaPoseState.armSlot == null)
			{
				return null;
			}
			SingleSlot armSlot = danaPoseState.armSlot;
			if (string.IsNullOrEmpty(armSlot.CurrentName))
			{
				return null;
			}
			SingleSlot armSlot2 = danaController.State.armSlot;
			if (armSlot2.parent == null)
			{
				return null;
			}
			int childCount = armSlot2.parent.childCount;
			for (int i = 0; i < childCount; i++)
			{
				Transform child = armSlot2.parent.GetChild(i);
				GameObject gameObject = child.gameObject;
				if (gameObject.activeSelf && SingleSlot.NameMatches(gameObject.name, armSlot.CurrentName))
				{
					return gameObject;
				}
			}
			return null;
		}
	}
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;

public class ArinIdleTalk : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CTalkRoutine_003Ed__6 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public ArinIdleTalk _003C_003E4__this;

		public int stage;

		public bool countNag;

		private RageReaction _003Crage_003E5__2;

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
		public _003CTalkRoutine_003Ed__6(int _003C_003E1__state)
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
			//IL_01f3: Expected I4, but got I8
			//IL_0287: Expected I4, but got Obj
			//IL_0070: Expected Obj, but got I4
			ArinIdleTalk arinIdleTalk = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					arinIdleTalk.talking = true;
					bool flag = stage == 0;
					string prefix;
					if (!flag)
					{
						object obj = stage - 1;
						if (flag)
						{
							prefix = "idle_2nd";
						}
						else
						{
							prefix = (((nint)obj == 1) ? "idle_3rd" : "idle_4th");
						}
					}
					else
					{
						prefix = "idle_1st";
					}
					if (countNag)
					{
						int nagCount = arinIdleTalk.nagCount + 1;
						arinIdleTalk.nagCount = nagCount;
					}
					_003Crage_003E5__2 = RageReaction.Instance;
					string text = ArinRequest.RandomLine(prefix);
					if (!(_003Crage_003E5__2 != null) || string.IsNullOrEmpty(text))
					{
						goto IL_0266;
					}
					if ((object)_003Crage_003E5__2 != null)
					{
						_003Crage_003E5__2.ShowArinText(text);
						if ((object)_003Crage_003E5__2 != null)
						{
							IEnumerator enumerator = _003Crage_003E5__2.WaitLine();
							_003C_003E2__current = enumerator;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_02ef;
				}
				RageReaction rageReaction = _003Crage_003E5__2;
				_003C_003E1__state = -1;
				if ((object)_003Crage_003E5__2 != null)
				{
					if (!rageReaction.IsPlaying)
					{
						_003Crage_003E5__2.ClearLines();
					}
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0266;
					}
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0266:
			arinIdleTalk.talking = false;
			goto IL_02ef;
			IL_02ef:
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

	[Tooltip("Seconds without confirming a combo before Arin speaks (repeats while idle). Clicks and picking actions don't count")]
	[SerializeField]
	private float idleSeconds = 20f;

	private float idleTime;

	private int nagCount;

	private bool talking;

	private void Update()
	{
		UnityEngine.Object obj = ActionOrderManager.Instance;
		if (ActionOrderManager.Instance != null)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v48 @ rbx_v1 (UnityEngine.Object)+20]");
			if ((nint)0 != 0)
			{
				nagCount = 0;
			}
		}
		if (!talking && CanTalk())
		{
			float deltaTime = Time.deltaTime;
			float num = (idleTime = deltaTime + idleTime);
			if (!(idleSeconds > num))
			{
				idleTime = 0f;
				_003CTalkRoutine_003Ed__6 obj2 = new _003CTalkRoutine_003Ed__6(0);
				obj2._003C_003E1__state = 0;
				obj2._003C_003E4__this = this;
				obj2.stage = nagCount;
				obj2.countNag = true;
				Coroutine coroutine = StartCoroutine(obj2);
			}
		}
		else
		{
			idleTime = 0f;
		}
	}

	private IEnumerator TalkRoutine()
	{
		_003CTalkRoutine_003Ed__6 obj = new _003CTalkRoutine_003Ed__6(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.stage = nagCount;
		obj.countNag = true;
		return obj;
	}

	[IteratorStateMachine(typeof(_003CTalkRoutine_003Ed__6))]
	private IEnumerator TalkRoutine(int stage, bool countNag)
	{
		_003CTalkRoutine_003Ed__6 obj = new _003CTalkRoutine_003Ed__6(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.stage = stage;
		obj.countNag = countNag;
		return obj;
	}

	private static bool CanTalk()
	{
		//IL_0442: Expected I4, but got Obj
		if (MassageStateManager.Instance != null)
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			if ((object)MassageStateManager.Instance == null)
			{
				goto IL_0434;
			}
			MassageState massageState = massageStateManager.State;
			if (massageStateManager.State != null && !massageStateManager.State.IsSessionOver && massageState.relaxation < 100f)
			{
				UnityEngine.Object obj = ActionOrderManager.Instance;
				bool flag = ActionOrderManager.Instance == null;
				if (!flag)
				{
					if ((object)ActionOrderManager.Instance == null)
					{
						goto IL_0434;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v89 @ rbx_v7 (UnityEngine.Object)+20]");
					if ((nint)0 == (flag ? 1 : 0) && !SRouteMassage.IsOn)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
						UnityEngine.Object obj2 = default;
						if (obj2 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1805027D0");
							object obj3 = default;
							if (obj3 == null)
							{
								goto IL_0434;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v112 @ rax_v48+B0]");
							if ((nint)0 != 0)
							{
								goto IL_042e;
							}
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
						UnityEngine.Object obj4 = default;
						if (obj4 != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
							object obj5 = default;
							if (obj5 == null)
							{
								goto IL_0434;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v114 @ rax_v25+20]");
							if ((nint)0 == 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502790");
								object obj6 = default;
								if (obj6 == null)
								{
									goto IL_0434;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v115 @ rax_v26+D9]");
								if ((nint)0 == 0)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
									UnityEngine.Object obj7 = default;
									bool flag2 = obj7 != null;
									bool flag3 = !flag2;
									UnityEngine.Object obj8 = null;
									if (!flag3)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502850");
										SleepCutController sleepCutController = default;
										if ((object)sleepCutController == null)
										{
											goto IL_0434;
										}
										bool isOpen = sleepCutController.IsOpen;
										obj8 = null;
										if (isOpen)
										{
											goto IL_042e;
										}
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502690");
									UnityEngine.Object obj9 = default;
									if (!(obj9 != null))
									{
										goto IL_03a1;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180502690");
									object obj10 = default;
									if (obj10 == null)
									{
										goto IL_0434;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v117 @ rax_v42+E0]");
									if ((nint)0 == 0)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v117 @ rax_v42+160]");
										if ((nint)0 == 0)
										{
											goto IL_03a1;
										}
									}
								}
							}
						}
					}
				}
			}
		}
		goto IL_042e;
		IL_03a1:
		if (MassageTutorial.IsRunning)
		{
			goto IL_042e;
		}
		UIManager uIManager = UnityEngine.Object.FindFirstObjectByType<UIManager>();
		if (uIManager == null)
		{
			return true;
		}
		if ((object)uIManager != null)
		{
			return !uIManager.IsChangingPose;
		}
		goto IL_0434;
		IL_0434:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
		IL_042e:
		return false;
	}
}

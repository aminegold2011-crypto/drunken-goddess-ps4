using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace LockerMiniGame
{
	public class ChangingRoomManager : MonoBehaviour
	{
		[Serializable]
		public class SitPose
		{
			public Image body;

			public Image blush;

			public Image eyebrow;

			[Tooltip("Eye 1, 2, 3 ... (index 0 = eye 1)")]
			public Image[] eyes;

			[Tooltip("Shut eyes, used for blinking")]
			public Image eyeClosed;

			[Tooltip("Mouth 1, 2, 3 (index 0 = mouth 1)")]
			public Image[] mouths;

			public SitPose()
			{
				Image[] array = new Image[5];
				eyes = array;
				Image[] array2 = new Image[3];
				mouths = array2;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			}
		}

		private struct Turn
		{
			public RoomPhase phase;

			public int step;
		}

		private enum State
		{
			Select = 0,
			Busy = 1,
			Warning = 2,
			Finished = 3
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass129_0
		{
			public int k;

			public ChangingRoomManager _003C_003E4__this;

			internal void _003CStart_003Eb__1()
			{
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				if (changingRoomManager._state == State.Select)
				{
					changingRoomManager._selected = k;
					changingRoomManager.Play(changingRoomManager.sfxSelect);
					changingRoomManager.UpdateSizeUI();
					changingRoomManager.RefreshAwarenessText();
				}
			}
		}

		[CompilerGenerated]
		private sealed class _003CClosedTurn_003Ed__143 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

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
			public _003CClosedTurn_003Ed__143(int _003C_003E1__state)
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
				//IL_00d9: Expected I4, but got I8
				//IL_012c: Expected I4, but got Obj
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						_003C_003E4__this.SetUIVisible(on: false);
						_003C_003E4__this.ClearLog();
						string line = LockerTexts.Get("room.log.closed");
						_003C_003E4__this.AddLog(line);
						WaitForSeconds waitForSeconds = new WaitForSeconds(changingRoomManager.closedTurnSeconds);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_011e;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_011e;
					}
					_003C_003E4__this.ClearLog();
					_003C_003E4__this.SetUIVisible(on: true);
				}
				return false;
				IL_011e:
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
		private sealed class _003CEndGame_003Ed__172 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

			private float _003CmusicStart_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003CEndGame_003Ed__172(int _003C_003E1__state)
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
				//IL_0110: Expected I4, but got I8
				//IL_0340: Expected I4, but got Obj
				//IL_00d1: Expected F4, but got I4
				//IL_00da: Expected F4, but got I4
				//IL_00b8: Expected F4, but got I4
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0332;
					}
					changingRoomManager._state = State.Finished;
					if ((bool)changingRoomManager._music)
					{
						if ((object)changingRoomManager._music == null)
						{
							goto IL_0332;
						}
						float volume = changingRoomManager._music.volume;
						_003CmusicStart_003E5__2 = volume;
						num = 0f;
					}
					else
					{
						_003CmusicStart_003E5__2 = 0f;
						float volume = 0f;
						num = 0f;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0324;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0332;
					}
					bool flag = !(0.01f < changingRoomManager.exitFadeTime);
					float volume = 0.01f;
					if (!flag)
					{
						volume = changingRoomManager.exitFadeTime;
					}
					float num2 = deltaTime / volume;
					num = num2 + _003Ct_003E5__3;
				}
				_003Ct_003E5__3 = num;
				if (1f > num)
				{
					_003C_003E4__this.SetFade(num);
					if ((bool)changingRoomManager._music)
					{
						if ((object)changingRoomManager._music == null)
						{
							goto IL_0332;
						}
						float num3 = 1f - _003Ct_003E5__3;
						float volume2 = num3 * _003CmusicStart_003E5__2;
						changingRoomManager._music.volume = volume2;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_003C_003E4__this.SetFade(1f);
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				object arg = default;
				string message = $"[ChangingRoom] Finished. Awareness {arg}.";
				Debug.Log(message);
				if (DataManager.instance != null)
				{
					DataManager instance = DataManager.instance;
					if ((object)DataManager.instance != null)
					{
						if (instance.nowPlayer == null)
						{
							goto IL_03c5;
						}
						DataManager instance2 = DataManager.instance;
						if ((object)DataManager.instance != null)
						{
							PlayerData nowPlayer = instance2.nowPlayer;
							if (instance2.nowPlayer != null)
							{
								nowPlayer.lockerRoomDoneDay = nowPlayer.daysSinceArinArrived;
								goto IL_03c5;
							}
						}
					}
					goto IL_0332;
				}
				goto IL_03c5;
				IL_0332:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_03c5:
				LockerFlow.Pending = LockerReturn.Done;
				SceneManager.LoadScene(changingRoomManager.returnScene);
				goto IL_0324;
				IL_0324:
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
		private sealed class _003CExtraNakedAction_003Ed__150 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

			public int step;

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
			public _003CExtraNakedAction_003Ed__150(int _003C_003E1__state)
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
				//IL_0012: Expected Obj, but got I8
				//IL_002c: Expected Obj, but got I8
				while (true)
				{
					int num = _003C_003E1__state;
					if (_003C_003E1__state > 11)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v52 @ rdx_v1+49F6F8+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)");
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
		private sealed class _003CFadeInText_003Ed__190 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Text t;

			private Color _003Cc_003E5__2;

			private float _003Ck_003E5__3;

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
			public _003CFadeInText_003Ed__190(int _003C_003E1__state)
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
				//IL_00af: Expected I4, but got I8
				//IL_017c: Expected I4, but got Obj
				//IL_0079: Expected VT, but got F4
				//IL_0169: Expected VT, but got Ref
				//IL_011d: Expected VT, but got Ref
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)t == null)
					{
						goto IL_016e;
					}
					Color color = t.color;
					_003Ck_003E5__3 = 0f;
					_003Cc_003E5__2 = (Color)color.r;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_019e;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num = deltaTime * 4f;
					float num2 = num + _003Ck_003E5__3;
					_003Ck_003E5__3 = num2;
				}
				object obj = default;
				if (1f > _003Ck_003E5__3)
				{
					_ = _003Ck_003E5__3;
					if ((object)t != null)
					{
						t.color = (Color)(&obj);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else
				{
					_ = 1065353216;
					if ((object)t != null)
					{
						t.color = (Color)(&obj);
						goto IL_019e;
					}
				}
				goto IL_016e;
				IL_019e:
				return false;
				IL_016e:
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
		private sealed class _003CFadeTo_003Ed__196 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

			public float target;

			public float time;

			private float _003Cstart_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003CFadeTo_003Ed__196(int _003C_003E1__state)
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
				//IL_00e5: Expected I4, but got I8
				//IL_022a: Expected I4, but got Obj
				//IL_017d: Expected F4, but got I4
				//IL_00af: Expected F4, but got I4
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				float num;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						if (!changingRoomManager.fade)
						{
							goto IL_0216;
						}
						if ((object)changingRoomManager.fade != null)
						{
							_003Cstart_003E5__2 = changingRoomManager.fade.color.a;
							num = 0f;
							goto IL_0256;
						}
					}
					goto IL_021c;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_0216;
				}
				_003C_003E1__state = -1;
				float deltaTime = Time.deltaTime;
				bool flag = !(0.01f < time);
				float num2 = 0.01f;
				if (!flag)
				{
					num2 = time;
				}
				float num3 = deltaTime / num2;
				num = num3 + _003Ct_003E5__3;
				goto IL_0256;
				IL_0216:
				return false;
				IL_0256:
				_003Ct_003E5__3 = num;
				if (1f > num)
				{
					if (!(0f > num))
					{
						if (num > 1f)
						{
							num = 1f;
						}
					}
					else
					{
						num = 0f;
					}
					if ((object)_003C_003E4__this != null)
					{
						float num4 = target - _003Cstart_003E5__2;
						float num5 = num4 * num;
						float fade = num5 + _003Cstart_003E5__2;
						_003C_003E4__this.SetFade(fade);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)_003C_003E4__this != null)
				{
					_003C_003E4__this.SetFade(target);
					goto IL_0216;
				}
				goto IL_021c;
				IL_021c:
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
		private sealed class _003CFirstTurn_003Ed__133 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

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
			public _003CFirstTurn_003Ed__133(int _003C_003E1__state)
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
				//IL_00ba: Expected I4, but got I8
				//IL_0102: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						IEnumerator enumerator = _003C_003E4__this.FadeTo(0f, 0.4f);
						_003C_003E2__current = enumerator;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_00f4;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_00f4;
					}
					_003C_003E4__this.BeginTurn(0);
				}
				return false;
				IL_00f4:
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
		private sealed class _003CHoldPeek_003Ed__155 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

			public float seconds;

			private float _003Ct_003E5__2;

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
			public _003CHoldPeek_003Ed__155(int _003C_003E1__state)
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
				//IL_003b: Expected I4, but got I8
				//IL_0047: Expected F4, but got I4
				//IL_007d: Expected I4, but got I8
				//IL_01c1: Expected I4, but got Obj
				//IL_021d: Expected F4, but got I4
				//IL_0179: Expected F4, but got I4
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = _003C_003E1__state;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01ad;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num = deltaTime + _003Ct_003E5__2;
					_003Ct_003E5__2 = num;
				}
				if (!(seconds > _003Ct_003E5__2))
				{
					goto IL_01ad;
				}
				if ((object)_003C_003E4__this != null)
				{
					float deltaTime2 = Time.deltaTime;
					float num2 = changingRoomManager._peekLeft - deltaTime2;
					bool flag = !(0f < num2);
					float peekLeft = 0f;
					if (!flag)
					{
						peekLeft = num2;
					}
					changingRoomManager._peekLeft = peekLeft;
					if ((bool)changingRoomManager.peekTimeFill)
					{
						bool flag2 = !(0.01f < changingRoomManager._peekTotal);
						float num3 = 0.01f;
						if (!flag2)
						{
							num3 = changingRoomManager._peekTotal;
						}
						float num4 = changingRoomManager._peekLeft / num3;
						if (!(0f > num4))
						{
							if (num4 > 1f)
							{
								num4 = 1f;
							}
						}
						else
						{
							num4 = 0f;
						}
						if ((object)changingRoomManager.peekTimeFill == null)
						{
							goto IL_01b3;
						}
						changingRoomManager.peekTimeFill.fillAmount = num4;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				goto IL_01b3;
				IL_01ad:
				return false;
				IL_01b3:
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
		private sealed class _003CNormalPeek_003Ed__145 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

			private Coroutine _003Clogs_003E5__2;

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
			public _003CNormalPeek_003Ed__145(int _003C_003E1__state)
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
				//IL_0445: Expected I4, but got I8
				//IL_06ce: Expected Obj, but got I
				//IL_05d4: Expected Obj, but got I
				//IL_005a: Expected Obj, but got I
				//IL_04d4: Expected Obj, but got I
				//IL_060d: Expected I, but got Obj
				//IL_0612: Expected I, but got Obj
				//IL_0622: Expected Obj, but got I
				//IL_0093: Expected Obj, but got I
				//IL_00a0: Invalid comparison between VT and Obj
				//IL_0502: Invalid comparison between F4 and I
				//IL_012d: Expected Obj, but got I
				//IL_0646: Expected Obj, but got I
				//IL_00c4: Invalid comparison between VT and Obj
				//IL_056e: Expected F4, but got I4
				//IL_0532: Expected F4, but got I
				//IL_01ef: Expected Obj, but got I
				//IL_0160: Expected Obj, but got I
				//IL_018a: Expected I, but got Obj
				//IL_07bf: Expected I, but got Obj
				//IL_07d7: Expected Obj, but got I
				//IL_0109: Expected F4, but got I
				//IL_035f: Expected Obj, but got I
				//IL_021c: Expected Obj, but got I
				//IL_01bf: Expected Obj, but got I
				//IL_0588: Expected Obj, but got I
				//IL_0398: Expected I, but got Obj
				//IL_03a8: Expected Obj, but got I
				//IL_0715: Expected I4, but got Obj
				//IL_040f: Expected I, but got Obj
				//IL_03cc: Expected Obj, but got I
				//IL_03d1: Expected I, but got Obj
				//IL_027b: Expected I, but got Obj
				//IL_02ad: Invalid comparison between VT and I4
				//IL_032f: Expected Obj, but got I
				MonoBehaviour monoBehaviour = _003C_003E4__this;
				Turn turn;
				nint num5;
				nint num3 = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					bool flag = (object)_003C_003E4__this == null;
					_003CNormalPeek_003Ed__145 obj = this;
					if (!flag)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2B0]");
						bool flag2 = (nint)0 == 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2B0]");
						obj = (_003CNormalPeek_003Ed__145)0;
						if (!flag2)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2B0]");
							nint num = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2B8]");
							turn = ((List<Turn>)num)[0];
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+20]");
							float num4;
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+20]");
								_003CNormalPeek_003Ed__145 obj2 = (_003CNormalPeek_003Ed__145)0;
								if (turn < obj2._003C_003E2__current)
								{
									bool flag3 = turn >= obj2._003C_003E2__current;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2B8]");
									nint num2 = 0;
									num3 = 0;
									obj = obj2;
									if (!flag3)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v375 @ rax_v65 (LockerMiniGame.ChangingRoomManager+<NormalPeek>d__145)+20+v360 @ rax_v33 (LockerMiniGame.ChangingRoomManager+Turn)*4]");
										num4 = 0f;
										goto IL_011c;
									}
									throw new IndexOutOfRangeException();
								}
							}
							num4 = 5f;
							goto IL_011c;
						}
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0661;
					}
					_003C_003E1__state = -1;
					bool flag4 = (object)_003C_003E4__this == null;
					num5 = num3;
					_003CNormalPeek_003Ed__145 obj = this;
					if (!flag4)
					{
						goto IL_0471;
					}
				}
				goto IL_066f;
				IL_06fc:
				_ = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+218]");
				if ((bool)(UnityEngine.Object)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+218]");
					bool flag5 = (nint)0 == 0;
					nint num2 = unchecked((nint)null);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+218]");
					_003CNormalPeek_003Ed__145 obj = (_003CNormalPeek_003Ed__145)0;
					if (flag5)
					{
						goto IL_066f;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+218]");
					((GameObject)0).SetActive(value: true);
					num3 = unchecked((nint)null);
				}
				_003CPeekLogs_003Ed__148 routine = new _003CPeekLogs_003Ed__148(0)
				{
					_003C_003E1__state = 0,
					_003C_003E4__this = _003C_003E4__this,
					turn = turn
				};
				Coroutine coroutine = _003C_003E4__this.StartCoroutine(routine);
				_003Clogs_003E5__2 = coroutine;
				num5 = unchecked((nint)null);
				goto IL_0471;
				IL_0661:
				return false;
				IL_011c:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+230]");
				bool flag6 = (UnityEngine.Object)0;
				bool flag7 = !flag6;
				num3 = 0;
				if (!flag7)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+230]");
					object obj3 = 0;
					string text = LockerTexts.Get("room.button.more");
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+230]");
					bool flag8 = (nint)0 == 0;
					nint num2 = unchecked((nint)null);
					num3 = 0;
					_003CNormalPeek_003Ed__145 obj = (_003CNormalPeek_003Ed__145)(object)"room.button.more";
					if (flag8)
					{
						goto IL_066f;
					}
					object obj4 = obj3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v797 @ r8_v23+5E8]");
					object obj5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v797 @ r8_v23+5F0]");
					num3 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v797 @ r8_v23+5E8] (should have been resolved before IL gen)");
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+310]");
				if ((bool)(UnityEngine.Object)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+310]");
					object obj6 = 0;
					object[] array = new object[1];
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					if (array != null)
					{
						_003CNormalPeek_003Ed__145 obj7 = default;
						if (obj7 != null)
						{
							nint num6 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v883 @ rdx_v35 (Il2CppClass<System.Object[]>)+40]");
							nint num2 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v883 @ rdx_v35 (Il2CppClass<System.Object[]>)+40]");
							Turn turn2 = ((List<Turn>)(object)obj7)[0];
							bool flag9 = turn2 == (Turn)(object)0;
							_003CNormalPeek_003Ed__145 obj = obj7;
							if (flag9)
							{
								Turn turn3 = ((List<Turn>)(object)obj)[(int)num2];
								throw turn3;
							}
						}
						array[0] = obj7;
						string text2 = LockerTexts.Format("room.button.more.cost", array);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+310]");
						if ((nint)0 != 0)
						{
							object obj8 = obj6;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v912 @ r8_v21+5E8]");
							object obj5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v912 @ r8_v21+5F0]");
							num3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v912 @ r8_v21+5E8] (should have been resolved before IL gen)");
							goto IL_06fc;
						}
					}
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				goto IL_06fc;
				IL_066f:
				throw new NullReferenceException();
				IL_0471:
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2E4]");
				if ((nint)0 > (nint)0)
				{
					float deltaTime = Time.deltaTime;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2E4]");
					float num7 = 0f - deltaTime;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+220]");
					if ((bool)(UnityEngine.Object)0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2E8]");
						bool flag10 = !(0.01f < 0f);
						float num8 = 0.01f;
						if (!flag10)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2E8]");
							num8 = 0f;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+2E4]");
						float num9 = 0f / num8;
						if (!(0f > num9))
						{
							if (num9 > 1f)
							{
								num9 = 1f;
							}
						}
						else
						{
							num9 = 0f;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+220]");
						bool flag11 = (nint)0 == 0;
						nint num2 = unchecked((nint)null);
						num3 = num5;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+220]");
						_003CNormalPeek_003Ed__145 obj = (_003CNormalPeek_003Ed__145)0;
						if (flag11)
						{
							goto IL_066f;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+220]");
						((Image)0).fillAmount = num9;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_003C_003E4__this.StopCoroutine(_003Clogs_003E5__2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+218]");
				if ((bool)(UnityEngine.Object)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+218]");
					bool flag12 = (nint)0 == 0;
					nint num2 = unchecked((nint)null);
					num3 = unchecked((nint)null);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+218]");
					_003CNormalPeek_003Ed__145 obj = (_003CNormalPeek_003Ed__145)0;
					if (flag12)
					{
						goto IL_066f;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rsi_v1 (UnityEngine.MonoBehaviour)+218]");
					((GameObject)0).SetActive(value: false);
				}
				_ = 0;
				_003C_003E4__this.RefreshAwarenessText();
				goto IL_0661;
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
		private sealed class _003COpenTurn_003Ed__144 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

			public int size;

			private int _003Cstep_003E5__2;

			private float _003Cfrom_003E5__3;

			private float _003Cto_003E5__4;

			private float _003Ct_003E5__5;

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
			public _003COpenTurn_003Ed__144(int _003C_003E1__state)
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
				//IL_0012: Expected Obj, but got I8
				//IL_002c: Expected Obj, but got I8
				while (true)
				{
					int num = _003C_003E1__state;
					if (_003C_003E1__state > 8)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v59 @ rdx_v1+4A0C80+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v62 @ rcx_v3 (should have been resolved before IL gen)");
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
		private sealed class _003CPeekLogs_003Ed__148 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

			public Turn turn;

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
			public _003CPeekLogs_003Ed__148(int _003C_003E1__state)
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
				//IL_0302: Expected I4, but got I8
				//IL_0385: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_00e7: Expected I4, but got I8
				//IL_0052: Expected I4, but got I8
				//IL_03b9: Invalid comparison between VT and I4
				//IL_03f4: Invalid comparison between VT and I4
				//IL_016f: Unknown result type (might be due to invalid IL or missing references)
				//IL_0174: Expected Obj, but got Unknown
				//IL_018b: Unknown result type (might be due to invalid IL or missing references)
				//IL_0190: Expected Obj, but got Unknown
				//IL_01a7: Unknown result type (might be due to invalid IL or missing references)
				//IL_01ac: Expected Obj, but got Unknown
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj == 1)
						{
							_003C_003E1__state = -1;
							if ((object)_003C_003E4__this == null)
							{
								goto IL_0377;
							}
							if (0f < changingRoomManager._peekLeft)
							{
								_003C_003E4__this.Play(changingRoomManager.sfxNewPanty);
								string line = LockerTexts.Get("room.log.newpanty");
								_003C_003E4__this.AddLog(line);
							}
						}
					}
					else
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this == null)
						{
							goto IL_0377;
						}
						if (0f < changingRoomManager._peekLeft)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C1A]");
							if ((nint)0 == 0)
							{
								_ = 1;
							}
							bool flag2 = turn == (Turn)(object)0;
							string key;
							if (!flag2)
							{
								object obj2 = turn - 1;
								if (!flag2)
								{
									object obj3 = obj2 - 1;
									if (!flag2)
									{
										object obj4 = obj3 - 1;
										if (flag2)
										{
											key = "room.log.naked";
										}
										else
										{
											key = (((nint)obj4 == 1) ? "room.log.dressing" : "room.log.close");
										}
									}
									else
									{
										key = "room.log.undress";
									}
								}
								else
								{
									key = "room.log.prep";
								}
							}
							else
							{
								key = "room.log.approach";
							}
							string line2 = LockerTexts.Get(key);
							_003C_003E4__this.AddLog(line2);
							if (turn == (Turn)(object)2 && changingRoomManager._undressVariant == 3 && changingRoomManager._pantyIndex >= 0 && changingRoomManager._peekSize >= changingRoomManager.dexMinSize && _003C_003E4__this.DiscoverPanty())
							{
								WaitForSeconds waitForSeconds = new WaitForSeconds(changingRoomManager.logLineInterval);
								_003C_003E2__current = waitForSeconds;
								_003C_003E1__state = 2;
								return true;
							}
						}
					}
					return false;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					string line3 = _003C_003E4__this.AwarenessLog();
					_003C_003E4__this.AddLog(line3);
					WaitForSeconds waitForSeconds2 = new WaitForSeconds(changingRoomManager.logLineInterval);
					_003C_003E2__current = waitForSeconds2;
					_003C_003E1__state = 1;
					return true;
				}
				goto IL_0377;
				IL_0377:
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
		private sealed class _003CPeekRoutine_003Ed__137 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

			private int _003Csize_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003CPeekRoutine_003Ed__137(int _003C_003E1__state)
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
				//IL_0012: Expected Obj, but got I8
				//IL_002c: Expected Obj, but got I8
				while (true)
				{
					int num = _003C_003E1__state;
					if (_003C_003E1__state > 7)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v52 @ rdx_v1+4A1470+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v54 @ rcx_v3 (should have been resolved before IL gen)");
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
		private sealed class _003CPunch_003Ed__198 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Transform tr;

			private float _003Ct_003E5__2;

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
			public _003CPunch_003Ed__198(int _003C_003E1__state)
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
				//IL_0020: Expected F4, but got I4
				//IL_0056: Expected I4, but got I8
				//IL_016f: Expected I4, but got Obj
				//IL_0155: Expected VT, but got Ref
				//IL_00eb: Expected F4, but got I4
				//IL_0124: Expected VT, but got Ref
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = _003C_003E1__state;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num = deltaTime / 0.4f;
					float num2 = num + _003Ct_003E5__2;
					_003Ct_003E5__2 = num2;
				}
				Vector3 vector = default;
				if (1f > _003Ct_003E5__2)
				{
					float num3 = _003Ct_003E5__2;
					if (!(0f > _003Ct_003E5__2))
					{
						if (num3 > 1f)
						{
							num3 = 1f;
						}
					}
					else
					{
						num3 = 0f;
					}
					float num4 = 1f - num3;
					float num5 = num4 * num4;
					float num6 = 1f - num5;
					if (0f > num6 || num6 > 1f)
					{
					}
					if ((object)tr != null)
					{
						tr.localScale = (Vector3)(&vector);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)tr != null)
				{
					tr.localScale = (Vector3)(&vector);
					return false;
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
		private sealed class _003CRestInTurn_003Ed__142 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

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
			public _003CRestInTurn_003Ed__142(int _003C_003E1__state)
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
				//IL_0243: Expected I4, but got I8
				//IL_02cb: Expected I4, but got Obj
				//IL_00c1: Unknown result type (might be due to invalid IL or missing references)
				//IL_00c6: Expected I4, but got Unknown
				//IL_00f0: Expected Obj, but got I4
				//IL_00f9: Expected I, but got Obj
				//IL_0101: Expected Obj, but got I4
				//IL_0134: Expected I, but got Obj
				//IL_0166: Expected Obj, but got I4
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					bool flag = (object)_003C_003E4__this == null;
					_003CRestInTurn_003Ed__142 obj = this;
					if (!flag)
					{
						_003C_003E4__this.ClearLog();
						object[] array = new object[1];
						obj = (_003CRestInTurn_003Ed__142)(object)changingRoomManager._deltas;
						bool flag2 = changingRoomManager._deltas == null;
						nint num = 1;
						if (!flag2)
						{
							if ((nint)obj._003C_003E2__current > 0)
							{
								int num2 = changingRoomManager._deltas + 32;
								string text = ((int*)num2)->ToString("+0;-0;0");
								bool flag3 = array == null;
								object obj2 = 0;
								num = unchecked((nint)"+0;-0;0");
								obj = (_003CRestInTurn_003Ed__142)num2;
								if (flag3)
								{
									goto IL_0285;
								}
								if (text != null)
								{
									nint num3 = (nint)array;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v288 @ rdx_v16 (Il2CppClass<System.Object[]>)+40]");
									num = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
									object obj3 = default;
									bool flag4 = obj3 == null;
									obj2 = 0;
									obj = (_003CRestInTurn_003Ed__142)(object)text;
									if (flag4)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
										object obj4 = default;
										throw obj4;
									}
								}
								if (array.Length > 0)
								{
									array[0] = text;
									string line = LockerTexts.Format("room.log.rest", array);
									_003C_003E4__this.AddLog(line);
									WaitForSeconds waitForSeconds = new WaitForSeconds(1.5f);
									_003C_003E2__current = waitForSeconds;
									_003C_003E1__state = 1;
									return true;
								}
							}
							IndexOutOfRangeException ex = new IndexOutOfRangeException();
							return (byte)(int)ex != 0;
						}
					}
					goto IL_0285;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					bool flag5 = (object)_003C_003E4__this == null;
					_003CRestInTurn_003Ed__142 obj = this;
					if (flag5)
					{
						goto IL_0285;
					}
					_003C_003E4__this.ClearLog();
				}
				return false;
				IL_0285:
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
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
			}
		}

		[CompilerGenerated]
		private sealed class _003CSitHintLog_003Ed__154 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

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
			public _003CSitHintLog_003Ed__154(int _003C_003E1__state)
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
				//IL_0097: Expected I4, but got I8
				//IL_0138: Expected I4, but got Obj
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(changingRoomManager.logLineInterval);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_012a;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_012a;
					}
					if (changingRoomManager._sitPose == _003C_003E1__state && changingRoomManager._peekLeft > 0f)
					{
						string line = LockerTexts.Get("room.log.sit.hint");
						_003C_003E4__this.AddLog(line);
					}
				}
				return false;
				IL_012a:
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
		private sealed class _003CSitOnChair_003Ed__153 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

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
			public _003CSitOnChair_003Ed__153(int _003C_003E1__state)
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
				//IL_0012: Expected Obj, but got I8
				//IL_002c: Expected Obj, but got I8
				while (true)
				{
					int num = _003C_003E1__state;
					if (_003C_003E1__state > 8)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v58 @ rdx_v1+4B6898+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v61 @ rcx_v3 (should have been resolved before IL gen)");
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
		private sealed class _003CWarningRoutine_003Ed__141 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public ChangingRoomManager _003C_003E4__this;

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
			public _003CWarningRoutine_003Ed__141(int _003C_003E1__state)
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
				//IL_01e2: Expected I4, but got I8
				//IL_02c9: Expected I4, but got Obj
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						changingRoomManager._state = State.Warning;
						_003C_003E4__this.Play(changingRoomManager.sfxWarning);
						changingRoomManager._warningAnswered = false;
						if ((bool)changingRoomManager.warningTitle)
						{
							string text = LockerTexts.Get("room.warn.title");
							if ((object)changingRoomManager.warningTitle == null)
							{
								goto IL_02bb;
							}
							changingRoomManager.warningTitle.text = text;
						}
						if ((bool)changingRoomManager.warningBody)
						{
							string text2 = LockerTexts.Get("room.warn.body");
							if ((object)changingRoomManager.warningBody == null)
							{
								goto IL_02bb;
							}
							changingRoomManager.warningBody.text = text2;
						}
						if ((bool)changingRoomManager.warningRoot)
						{
							if ((object)changingRoomManager.warningRoot == null)
							{
								goto IL_02bb;
							}
							changingRoomManager.warningRoot.SetActive(value: true);
						}
						goto IL_0201;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_02ff;
					}
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						goto IL_0201;
					}
				}
				goto IL_02bb;
				IL_0201:
				if (!changingRoomManager._warningAnswered)
				{
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if ((bool)changingRoomManager.warningRoot)
				{
					if ((object)changingRoomManager.warningRoot == null)
					{
						goto IL_02bb;
					}
					changingRoomManager.warningRoot.SetActive(value: false);
				}
				changingRoomManager._state = State.Busy;
				goto IL_02ff;
				IL_02ff:
				return false;
				IL_02bb:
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

		[Header("Turn timing (seconds)")]
		[Tooltip("How long a peek lasts, per phase: Approach, Prep, Undress, Naked, Dressing, Close")]
		public float[] peekSecondsByPhase = new float[6] { 7.5f, 7.5f, 7.5f, 7.5f, 7.5f, 7.5f };

		[Tooltip("Wait when the hole is left shut (0 %)")]
		public float closedTurnSeconds = 2f;

		[Tooltip("Knob turn time per 90-degree step")]
		public float knobStepTime = 0.25f;

		public float viewFadeTime = 0.25f;

		[Tooltip("Delay between log lines")]
		public float logLineInterval = 1.2f;

		[Header("Awareness change per hole size")]
		public int closedDelta = -30;

		public Vector2Int delta50 = (Vector2Int)15;

		public Vector2Int delta70;

		public int delta100 = 60;

		[Tooltip("A peek reaching this value shows the warning")]
		public int warnAt = 100;

		[Tooltip("'Keep watching' adds this much awareness and one more peek time; refused if it would reach Warn At")]
		public int extendCost = 5;

		[Tooltip("Smallest hole size (0 none, 1 = 50 %, 2 = 70 %, 3 = 100 %) at which today's panty gets into the dex")]
		public int dexMinSize = 2;

		[Tooltip("Seconds per 1-point step of the rolling awareness number")]
		public float awarenessTickTime = 0.025f;

		[Header("Extra naked action (Arin-alone days)")]
		[Tooltip("Arin-alone naked look-around: seconds per direction")]
		public float lookTurnSeconds = 1.2f;

		public float extraEndHold = 2f;

		public float sitDelay = 1f;

		[Tooltip("Old single 'Sit' frame only (used when the chair poses below are not set up)")]
		public float sitHold = 4f;

		[Header("Sitting on the chair (2026-12-13, Arin-alone days, naked step 1)")]
		[Tooltip("Arin sits on the chair only when S or M is at least this much; below it she just looks around and stands")]
		public float sitMinSM = 15f;

		[Tooltip("Chair pose 1: face 1/1/1, after this many seconds the eye steps start")]
		public float sitFirstHold = 1.4f;

		[Tooltip("Chair pose 1: seconds per expression step (eye 2, eye 3, eye 4 + mouth 2)")]
		public float sitFaceStep = 1f;

		[Tooltip("Chair pose 2 ('keep watching'): seconds per expression step (eye 4 + mouth 3, eye 2, eye 3)")]
		public float sit2FaceStep = 1.5f;

		[Tooltip("Seconds between blinks (random in this range)")]
		public Vector2 blinkInterval = (Vector2)1075838976;

		[Tooltip("How long the eyes stay shut in a blink")]
		public float blinkTime;

		[Header("Scene flow")]
		[Tooltip("Scene loaded when the last turn ends (for now: back to the lobby, in front of the locker)")]
		public string returnScene;

		public float exitFadeTime;

		[Header("Test values (used only when the scene runs without the main game)")]
		public RoomPhase testStartPhase;

		[Range(1f, 12f)]
		public int testMonth;

		public bool testAloneDay;

		[Tooltip("Test run: S or M is 15+ (Arin sits on the chair on an alone day)")]
		public bool testSitSM;

		[Header("Sound (volumes follow PlayerPrefs BGM / SE)")]
		public AudioClip bgm;

		[Range(0f, 1f)]
		public float bgmVolumeScale;

		public AudioClip sfxSelect;

		public AudioClip sfxPeek;

		public AudioClip sfxKnob;

		public AudioClip sfxReturn;

		public AudioClip sfxWarning;

		public AudioClip sfxNewPanty;

		public AudioClip sfxAwarenessTick;

		public AudioClip sfxExtend;

		[Header("References - views")]
		public GameObject lockerView;

		public GameObject roomView;

		public GameObject uiRoot;

		public Image hole0;

		public Image hole50;

		public Image hole70;

		public RectTransform knob;

		public Image dark50;

		public Image dark70;

		public Image dark100;

		public Image fade;

		[Header("References - room")]
		public Image doorOpen;

		public Image[] people;

		[Tooltip("Season order: 0 spring, 1 summer, 2 autumn, 3 winter")]
		public Image[] approach;

		public Image prepBody;

		public Image[] prepClothes;

		public Image[] undressBody;

		[Tooltip("Index = variant * 4 + season")]
		public Image[] undressClothes;

		[Tooltip("Panty layers of 'undress 4'")]
		public Image[] panties;

		[Tooltip("Underwear shown with each undress pose (2026-12-13): 1 bra, 2 panty, 3 panty, 4 none (pose 4 uses Panties)")]
		public Image[] undressUnderwear;

		public Image nakedStand;

		public Image nakedLook1;

		public Image nakedLook2;

		public Image dressing;

		public Image closeLocker;

		public Image sit;

		[Tooltip("'Sitting on the chair 1' (PSD group 'sitting on the chair 1')")]
		public SitPose sit1;

		[Tooltip("'Sitting on the chair 2' (PSD group 'sitting on the chair 2'), shown while 'keep watching' extends the peek")]
		public SitPose sit2;

		[Header("References - UI")]
		public Text statusText;

		public Text awarenessText;

		public Button peekButton;

		public Button[] sizeButtons;

		public RectTransform sizeCursor;

		[Tooltip("Panty dex: one icon + one '?' per slot")]
		public Image[] dexIcons;

		public GameObject[] dexUnknown;

		[Tooltip("Icon per panty id (slot 0 = panty1 ...). Empty slots stay '?'")]
		public Sprite[] pantyIcons;

		[Tooltip("Shown during a normal peek: time-left gauge + 'keep watching' button")]
		public GameObject peekUI;

		public Image peekTimeFill;

		public Button extendButton;

		public Text extendLabel;

		[Tooltip("Awareness shown next to the time-left gauge while peeking")]
		public Text peekAwarenessText;

		[Tooltip("'Keep watching' button height: two lines, the action and its awareness cost (the scene's button is 70)")]
		public float extendButtonHeight;

		public GameObject logRoot;

		public Text[] logLines;

		public GameObject warningRoot;

		public Text warningTitle;

		public Text warningBody;

		public Button warningYes;

		public Button warningNo;

		[Header("References - quit (Tools > WRMY > Locker MiniGame - Set Up Changing Room Quit)")]
		[Tooltip("'Quit' button (top right, while choosing a hole size)")]
		public Button quitButton;

		[Tooltip("Confirm window: title, body, Yes = quit, No = keep going")]
		public GameObject quitRoot;

		public Text quitTitle;

		public Text quitBody;

		public Button quitYes;

		public Button quitNo;

		private static readonly int[] SizeSteps = new int[4] { 0, 1, 2, 3 };

		private readonly List<Turn> _turns;

		private int _turnIndex;

		private State _state;

		private int _awareness;

		private int _shownAwareness;

		private int _awarenessTarget;

		private float _tickTimer;

		private int[] _deltas;

		private int _selected;

		private bool _warningAnswered;

		private bool _freeCloseUsed;

		private int _peekSize;

		private float _peekLeft;

		private float _peekTotal;

		private int _season;

		private bool _aloneDay;

		private bool _smSit;

		private int _undressVariant;

		private int _pantyIndex;

		private AudioSource _sfx;

		private AudioSource _music;

		private Text _extendCost;

		private bool _extendHover;

		private int _sitPose;

		private int _sitEye;

		private int _sitMouth;

		private bool _sitBlush;

		private bool _blinkShut;

		private float _blinkTimer;

		public readonly List<string> EditorTimeline;

		private float _editorStart;

		private readonly List<int> _sessionFound;

		private int _pendingDexPunch;

		private Turn Current
		{
			get
			{
				//IL_002d: Expected VT, but got Obj
				if (_turns != null)
				{
					return _turns[_turnIndex];
				}
				NullReferenceException ex = new NullReferenceException();
				return (Turn)ex;
			}
		}

		private bool HasSitPoses
		{
			get
			{
				if (sit1 == null)
				{
					return false;
				}
				SitPose sitPose = sit1;
				return sitPose.body != null;
			}
		}

		public int EditorBlinkCount { get; private set; }

		public bool EditorSequenceDone { get; private set; }

		private void Start()
		{
			//IL_02a8: Expected I4, but got I8
			//IL_0106: Expected Obj, but got I
			//IL_011a: Expected I, but got Obj
			//IL_02e5: Expected VT, but got I
			//IL_013c: Expected I, but got Obj
			//IL_014c: Expected Obj, but got I
			//IL_01bc: Expected Obj, but got I4
			//IL_1c58: Expected I, but got VT
			//IL_0448: Expected I, but got Obj
			//IL_06a4: Expected I, but got Obj
			//IL_0475: Expected I4, but got Obj
			//IL_0495: Expected I, but got Obj
			//IL_036c: Expected VT, but got I4
			//IL_0375: Unknown result type (might be due to invalid IL or missing references)
			//IL_037a: Expected Obj, but got Unknown
			//IL_0766: Expected I, but got Obj
			//IL_06eb: Expected I, but got Obj
			//IL_04c1: Expected I, but got Obj
			//IL_03d7: Expected VT, but got I4
			//IL_081e: Expected I, but got Obj
			//IL_07ad: Expected I, but got Obj
			//IL_0898: Expected I, but got Obj
			//IL_04e5: Expected Obj, but got I
			//IL_04f9: Expected I, but got Obj
			//IL_061b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0620: Expected Obj, but got Unknown
			//IL_0950: Expected I, but got Obj
			//IL_0527: Expected I, but got Obj
			//IL_08df: Expected I, but got Obj
			//IL_09ca: Expected I, but got Obj
			//IL_0553: Expected I, but got Obj
			//IL_0a9d: Expected I, but got Obj
			//IL_0a11: Expected I, but got Obj
			//IL_0b60: Expected I, but got Obj
			//IL_0ae4: Expected I, but got Obj
			//IL_05ce: Expected I, but got Obj
			//IL_0c19: Expected I, but got Obj
			//IL_0ba7: Expected I, but got Obj
			//IL_05f9: Expected Obj, but got I
			//IL_0603: Expected I, but got Obj
			//IL_0d56: Unknown result type (might be due to invalid IL or missing references)
			//IL_0d5b: Expected Obj, but got Unknown
			//IL_0d8a: Expected I, but got Obj
			//IL_0e18: Unknown result type (might be due to invalid IL or missing references)
			//IL_0e1d: Expected Obj, but got Unknown
			//IL_0e4c: Expected I, but got Obj
			//IL_0eda: Unknown result type (might be due to invalid IL or missing references)
			//IL_0edf: Expected Obj, but got Unknown
			//IL_0f0e: Expected I, but got Obj
			//IL_0f9c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0fa1: Expected Obj, but got Unknown
			//IL_0fd0: Expected I, but got Obj
			//IL_105e: Unknown result type (might be due to invalid IL or missing references)
			//IL_1063: Expected Obj, but got Unknown
			//IL_1092: Expected I, but got Obj
			//IL_1120: Unknown result type (might be due to invalid IL or missing references)
			//IL_1125: Expected Obj, but got Unknown
			//IL_1154: Expected I, but got Obj
			//IL_11e2: Unknown result type (might be due to invalid IL or missing references)
			//IL_11e7: Expected Obj, but got Unknown
			//IL_1216: Expected I, but got Obj
			//IL_12a4: Unknown result type (might be due to invalid IL or missing references)
			//IL_12a9: Expected Obj, but got Unknown
			//IL_12cc: Expected I, but got Obj
			//IL_1312: Unknown result type (might be due to invalid IL or missing references)
			//IL_1317: Expected Obj, but got Unknown
			//IL_131c: Expected I, but got Obj
			//IL_13c1: Unknown result type (might be due to invalid IL or missing references)
			//IL_13c6: Expected Obj, but got Unknown
			//IL_13cb: Expected I, but got Obj
			//IL_14ec: Unknown result type (might be due to invalid IL or missing references)
			//IL_14f1: Expected Obj, but got Unknown
			//IL_1520: Expected I, but got Obj
			//IL_15ae: Unknown result type (might be due to invalid IL or missing references)
			//IL_15b3: Expected Obj, but got Unknown
			//IL_15e2: Expected I, but got Obj
			//IL_1670: Unknown result type (might be due to invalid IL or missing references)
			//IL_1675: Expected Obj, but got Unknown
			//IL_16a4: Expected I, but got Obj
			//IL_1732: Unknown result type (might be due to invalid IL or missing references)
			//IL_1737: Expected Obj, but got Unknown
			//IL_1766: Expected I, but got Obj
			//IL_17f4: Unknown result type (might be due to invalid IL or missing references)
			//IL_17f9: Expected Obj, but got Unknown
			//IL_181c: Expected I, but got Obj
			//IL_186b: Unknown result type (might be due to invalid IL or missing references)
			//IL_1870: Expected Obj, but got Unknown
			//IL_1ba3: Expected I4, but got I8
			//IL_1b61: Expected I, but got Obj
			//IL_1924: Expected I, but got Obj
			//IL_1949: Unknown result type (might be due to invalid IL or missing references)
			//IL_194e: Expected Obj, but got Unknown
			//IL_197e: Expected I, but got Obj
			//IL_1995: Unknown result type (might be due to invalid IL or missing references)
			//IL_199a: Expected Obj, but got Unknown
			//IL_19bb: Expected I, but got Obj
			//IL_1a3a: Expected I, but got Obj
			//IL_1a8e: Expected I, but got Obj
			//IL_1b0c: Unknown result type (might be due to invalid IL or missing references)
			//IL_1b11: Expected Obj, but got Unknown
			//IL_1ab8: Expected I, but got Obj
			Cursor.lockState = CursorLockMode.None;
			Cursor.visible = true;
			Time.timeScale = 1f;
			SetupAudio();
			ReadGameData(out var startPhase, out var pantySeed);
			int undressVariant = UnityEngine.Random.Range(0, 4);
			_undressVariant = undressVariant;
			List<int> list = new List<int>();
			UnityEngine.Object obj = (UnityEngine.Object)(object)panties;
			bool flag = panties == null;
			nint num = 0;
			int num2 = 0;
			nint num3 = 0;
			UnityEngine.Object obj2 = null;
			UnityEngine.Object obj3 = (UnityEngine.Object)(object)panties;
			if (!flag)
			{
				object obj12 = default;
				UnityEngine.Object obj13 = default;
				object obj15 = default;
				UnityEngine.Object obj17 = default;
				object obj19 = default;
				UnityEngine.Object obj21 = default;
				object obj23 = default;
				UnityEngine.Object obj25 = default;
				object obj27 = default;
				UnityEngine.Object obj29 = default;
				object obj31 = default;
				UnityEngine.Object obj33 = default;
				object obj35 = default;
				UnityEngine.Object obj37 = default;
				object obj39 = default;
				UnityEngine.Object obj41 = default;
				object obj48 = default;
				UnityEngine.Object obj50 = default;
				object obj52 = default;
				UnityEngine.Object obj54 = default;
				object obj56 = default;
				UnityEngine.Object obj58 = default;
				object obj60 = default;
				UnityEngine.Object obj62 = default;
				object obj64 = default;
				object obj66 = default;
				while (true)
				{
					UnityEngine.Object obj4 = obj2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v309 @ rcx_v36 (UnityEngine.Object)+18]");
					if ((nint)obj4 < 0)
					{
						obj = (UnityEngine.Object)(object)panties;
						bool flag2 = panties == null;
						num = num3;
						if (flag2)
						{
							break;
						}
						int num4 = num2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+18]");
						if ((nint)num4 < (nint)0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+20+v124 @ rbx_v15 (System.Int32)*8]");
							bool flag3 = (UnityEngine.Object)0;
							bool flag4 = !flag3;
							num = unchecked((nint)null);
							if (!flag4)
							{
								bool flag5 = list == null;
								num = unchecked((nint)null);
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+20+v124 @ rbx_v15 (System.Int32)*8]");
								obj = (UnityEngine.Object)0;
								if (flag5)
								{
									break;
								}
								list.Add(num2);
								num = num2;
							}
							obj = (UnityEngine.Object)(object)panties;
							num2++;
							if (panties == null)
							{
								break;
							}
							num3 = num;
							obj2 = (UnityEngine.Object)num2;
							obj3 = (UnityEngine.Object)(object)panties;
							continue;
						}
						goto IL_1bd2;
					}
					bool flag6 = list == null;
					num = num3;
					obj = obj3;
					if (flag6)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v73 @ rax_v8 (System.Collections.Generic.List`1<System.Int32>)+18]");
					int pantyIndex;
					if ((nint)0 > (nint)0)
					{
						System.Random random = new System.Random(pantySeed);
						bool flag7 = random == null;
						num = pantySeed;
						obj = (UnityEngine.Object)(object)random;
						if (flag7)
						{
							break;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v73 @ rax_v8 (System.Collections.Generic.List`1<System.Int32>)+18]");
						int num5 = random.Next(0);
						pantyIndex = list[num5];
						num3 = num5;
					}
					else
					{
						pantyIndex = -1;
					}
					_pantyIndex = pantyIndex;
					obj = (UnityEngine.Object)(object)_turns;
					bool flag8 = _turns == null;
					num = num3;
					if (flag8)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+1C]");
					_ = (nint)0 + (nint)1;
					_ = 0;
					bool flag9 = startPhase > RoomPhase.Close;
					RoomPhase roomPhase = startPhase;
					Turn turn = (Turn)num3;
					if (!flag9)
					{
						while (true)
						{
							RoomPhase roomPhase2;
							switch (roomPhase)
							{
							case RoomPhase.Undress:
								roomPhase2 = roomPhase;
								break;
							case RoomPhase.Naked:
							{
								bool flag10 = !_aloneDay;
								bool flag11 = !flag10;
								roomPhase2 = (RoomPhase)((flag11 ? 1 : 0) + 1);
								break;
							}
							default:
								roomPhase2 = RoomPhase.Prep;
								break;
							}
							UnityEngine.Object obj5 = null;
							num = (nint)turn;
							while (true)
							{
								bool flag12 = _turns == null;
								obj = (UnityEngine.Object)(object)_turns;
								if (flag12)
								{
									break;
								}
								_turns.Add((Turn)roomPhase);
								obj5 = (UnityEngine.Object)(obj5 + 1);
								bool flag13 = (nint)obj5 < (nint)roomPhase2;
								num = (nint)roomPhase;
								if (flag13)
								{
									continue;
								}
								goto IL_039e;
							}
							break;
							IL_039e:
							RoomPhase roomPhase3 = roomPhase + 1;
							bool flag14 = roomPhase3 <= RoomPhase.Close;
							num3 = (nint)roomPhase;
							roomPhase = roomPhase3;
							turn = (Turn)roomPhase3;
							if (flag14)
							{
								continue;
							}
							goto IL_03e5;
						}
						break;
					}
					goto IL_03e5;
					IL_1bd2:
					throw new IndexOutOfRangeException();
					IL_1b23:
					if ((bool)warningRoot)
					{
						bool flag15 = (object)warningRoot == null;
						num = unchecked((nint)null);
						obj = warningRoot;
						if (flag15)
						{
							break;
						}
						warningRoot.SetActive(value: false);
					}
					ShowLockerView();
					RefreshDex(-1);
					RefreshAwarenessText();
					SetFade(1f);
					_003CFirstTurn_003Ed__133 obj6 = new _003CFirstTurn_003Ed__133(0);
					obj6._003C_003E1__state = 0;
					obj6._003C_003E4__this = this;
					Coroutine coroutine = StartCoroutine(obj6);
					return;
					IL_03e5:
					Button[] array = sizeButtons;
					bool flag16 = sizeButtons == null;
					num = num3;
					obj = null;
					UnityEngine.Object obj7 = null;
					UnityEngine.Object obj8 = null;
					if (flag16)
					{
						break;
					}
					while ((nint)obj8 < array.Length)
					{
						_003C_003Ec__DisplayClass129_0 CS_0024_003C_003E8__locals7 = new _003C_003Ec__DisplayClass129_0();
						bool flag17 = CS_0024_003C_003E8__locals7 == null;
						num = unchecked((nint)null);
						obj = (UnityEngine.Object)(object)CS_0024_003C_003E8__locals7;
						if (flag17)
						{
							goto end_IL_1c15;
						}
						CS_0024_003C_003E8__locals7._003C_003E4__this = this;
						CS_0024_003C_003E8__locals7.k = (int)obj7;
						obj = (UnityEngine.Object)(object)sizeButtons;
						bool flag18 = sizeButtons == null;
						num = (nint)this;
						if (flag18)
						{
							goto end_IL_1c15;
						}
						UnityEngine.Object obj9 = obj7;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+18]");
						bool flag19 = (nint)obj9 >= 0;
						num3 = (nint)this;
						if (!flag19)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+20+v129 @ rbx_v24 (UnityEngine.Object)*8]");
							bool flag20 = (UnityEngine.Object)0;
							bool flag21 = !flag20;
							num = unchecked((nint)null);
							if (!flag21)
							{
								obj = (UnityEngine.Object)(object)sizeButtons;
								bool flag22 = sizeButtons == null;
								num = unchecked((nint)null);
								if (flag22)
								{
									goto end_IL_1c15;
								}
								UnityEngine.Object obj10 = obj7;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+18]");
								bool flag23 = (nint)obj10 >= 0;
								num3 = unchecked((nint)null);
								if (flag23)
								{
									goto IL_1bd2;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+20+v129 @ rbx_v24 (UnityEngine.Object)*8]");
								num = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v305 @ rcx_v37 (UnityEngine.Object)+20+v129 @ rbx_v24 (UnityEngine.Object)*8]");
								if ((nint)0 == 0)
								{
									goto end_IL_1c15;
								}
								UnityAction unityAction = () =>
								{
									ChangingRoomManager changingRoomManager = CS_0024_003C_003E8__locals7._003C_003E4__this;
									if (changingRoomManager._state == State.Select)
									{
										changingRoomManager._selected = CS_0024_003C_003E8__locals7.k;
										changingRoomManager.Play(changingRoomManager.sfxSelect);
										changingRoomManager.UpdateSizeUI();
										changingRoomManager.RefreshAwarenessText();
									}
								};
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v793 @ rdx_v32 (Il2CppMethodInfo)+100]");
								bool flag24 = (nint)0 == 0;
								num = (nint)CS_0024_003C_003E8__locals7;
								obj = (UnityEngine.Object)(object)unityAction;
								if (flag24)
								{
									goto end_IL_1c15;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1428 @ rax_v213 (LockerMiniGame.ChangingRoomManager+<>c__DisplayClass129_0)+100]");
								((UnityEvent)0).AddListener(unityAction);
								num = (nint)unityAction;
							}
							array = sizeButtons;
							obj7 = (UnityEngine.Object)(obj7 + 1);
							bool flag25 = sizeButtons != null;
							obj8 = obj7;
							if (!flag25)
							{
								obj = obj7;
								goto end_IL_1c15;
							}
							continue;
						}
						goto IL_1bd2;
					}
					if ((bool)peekButton)
					{
						Button button = peekButton;
						bool flag26 = (object)peekButton == null;
						num = unchecked((nint)null);
						obj = peekButton;
						if (flag26)
						{
							break;
						}
						UnityAction unityAction2 = Peek;
						bool flag27 = button.onClick == null;
						num = (nint)this;
						obj = (UnityEngine.Object)(object)unityAction2;
						if (flag27)
						{
							break;
						}
						button.onClick.AddListener(unityAction2);
					}
					if ((bool)warningNo)
					{
						Button button2 = warningNo;
						bool flag28 = (object)warningNo == null;
						num = unchecked((nint)null);
						obj = warningNo;
						if (flag28)
						{
							break;
						}
						UnityAction unityAction3 = () =>
						{
							_warningAnswered = true;
						};
						bool flag29 = button2.onClick == null;
						num = (nint)this;
						obj = (UnityEngine.Object)(object)unityAction3;
						if (flag29)
						{
							break;
						}
						button2.onClick.AddListener(unityAction3);
					}
					if ((bool)warningYes)
					{
						bool flag30 = (object)warningYes == null;
						num = unchecked((nint)null);
						obj = warningYes;
						if (flag30)
						{
							break;
						}
						warningYes.interactable = false;
					}
					if ((bool)extendButton)
					{
						Button button3 = extendButton;
						bool flag31 = (object)extendButton == null;
						num = unchecked((nint)null);
						obj = extendButton;
						if (flag31)
						{
							break;
						}
						UnityAction unityAction4 = ExtendPeek;
						bool flag32 = button3.onClick == null;
						num = (nint)this;
						obj = (UnityEngine.Object)(object)unityAction4;
						if (flag32)
						{
							break;
						}
						button3.onClick.AddListener(unityAction4);
					}
					if ((bool)peekUI)
					{
						bool flag33 = (object)peekUI == null;
						num = unchecked((nint)null);
						obj = peekUI;
						if (flag33)
						{
							break;
						}
						peekUI.SetActive(value: false);
					}
					if ((bool)quitButton)
					{
						Button button4 = quitButton;
						bool flag34 = (object)quitButton == null;
						num = unchecked((nint)null);
						obj = quitButton;
						if (flag34)
						{
							break;
						}
						UnityAction unityAction5 = AskQuit;
						bool flag35 = button4.onClick == null;
						num = (nint)this;
						obj = (UnityEngine.Object)(object)unityAction5;
						if (flag35)
						{
							break;
						}
						button4.onClick.AddListener(unityAction5);
					}
					LockerUiFx.AddHover(quitButton);
					if ((bool)quitYes)
					{
						Button button5 = quitYes;
						bool flag36 = (object)quitYes == null;
						num = unchecked((nint)null);
						obj = quitYes;
						if (flag36)
						{
							break;
						}
						UnityAction unityAction6 = QuitNow;
						bool flag37 = button5.onClick == null;
						num = (nint)this;
						obj = (UnityEngine.Object)(object)unityAction6;
						if (flag37)
						{
							break;
						}
						button5.onClick.AddListener(unityAction6);
					}
					if ((bool)quitNo)
					{
						Button button6 = quitNo;
						bool flag38 = (object)quitNo == null;
						num = unchecked((nint)null);
						obj = quitNo;
						if (flag38)
						{
							break;
						}
						UnityAction unityAction7 = CloseQuit;
						bool flag39 = button6.onClick == null;
						num = (nint)this;
						obj = (UnityEngine.Object)(object)unityAction7;
						if (flag39)
						{
							break;
						}
						button6.onClick.AddListener(unityAction7);
					}
					if ((bool)quitRoot)
					{
						bool flag40 = (object)quitRoot == null;
						num = unchecked((nint)null);
						obj = quitRoot;
						if (flag40)
						{
							break;
						}
						quitRoot.SetActive(value: false);
					}
					Text[] array2 = new Text[8];
					bool flag41 = array2 == null;
					num = 8;
					obj = (UnityEngine.Object)(object)typeof(Text[]);
					if (flag41)
					{
						break;
					}
					bool flag42 = (object)statusText == null;
					num3 = 8;
					UnityEngine.Object typeFromHandle = (UnityEngine.Object)(object)typeof(Text[]);
					if (!flag42)
					{
						object obj11 = array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2327 @ rdx_v140+40]");
						num3 = 0;
						((_003C_003Ec__DisplayClass129_0)(object)statusText)._003CStart_003Eb__1();
						bool flag43 = obj12 == null;
						typeFromHandle = statusText;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2327 @ rdx_v140+40]");
						num = 0;
						obj = statusText;
						if (flag43)
						{
							((_003C_003Ec__DisplayClass129_0)(object)obj)._003CStart_003Eb__1();
							throw obj13;
						}
					}
					bool flag44 = array2.Length <= 0;
					obj = typeFromHandle;
					if (!flag44)
					{
						obj = (UnityEngine.Object)(array2 + 32);
						array2[0] = statusText;
						bool flag45 = (object)awarenessText == null;
						num3 = (nint)statusText;
						if (!flag45)
						{
							object obj14 = array2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2399 @ rdx_v138+40]");
							num3 = 0;
							((_003C_003Ec__DisplayClass129_0)(object)awarenessText)._003CStart_003Eb__1();
							bool flag46 = obj15 == null;
							obj = awarenessText;
							UnityEngine.Object obj16 = awarenessText;
							if (flag46)
							{
								((_003C_003Ec__DisplayClass129_0)(object)obj16)._003CStart_003Eb__1();
								throw obj17;
							}
						}
						if (array2.Length > 1)
						{
							obj = (UnityEngine.Object)(array2 + 40);
							array2[1] = awarenessText;
							bool flag47 = (object)warningTitle == null;
							num3 = (nint)awarenessText;
							if (!flag47)
							{
								object obj18 = array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2425 @ rdx_v136+40]");
								num3 = 0;
								((_003C_003Ec__DisplayClass129_0)(object)warningTitle)._003CStart_003Eb__1();
								bool flag48 = obj19 == null;
								obj = warningTitle;
								UnityEngine.Object obj20 = warningTitle;
								if (flag48)
								{
									((_003C_003Ec__DisplayClass129_0)(object)obj20)._003CStart_003Eb__1();
									throw obj21;
								}
							}
							if (array2.Length > 2)
							{
								obj = (UnityEngine.Object)(array2 + 48);
								array2[2] = warningTitle;
								bool flag49 = (object)warningBody == null;
								num3 = (nint)warningTitle;
								if (!flag49)
								{
									object obj22 = array2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2451 @ rdx_v134+40]");
									num3 = 0;
									((_003C_003Ec__DisplayClass129_0)(object)warningBody)._003CStart_003Eb__1();
									bool flag50 = obj23 == null;
									obj = warningBody;
									UnityEngine.Object obj24 = warningBody;
									if (flag50)
									{
										((_003C_003Ec__DisplayClass129_0)(object)obj24)._003CStart_003Eb__1();
										throw obj25;
									}
								}
								if (array2.Length > 3)
								{
									obj = (UnityEngine.Object)(array2 + 56);
									array2[3] = warningBody;
									bool flag51 = (object)extendLabel == null;
									num3 = (nint)warningBody;
									if (!flag51)
									{
										object obj26 = array2;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2477 @ rdx_v132+40]");
										num3 = 0;
										((_003C_003Ec__DisplayClass129_0)(object)extendLabel)._003CStart_003Eb__1();
										bool flag52 = obj27 == null;
										obj = extendLabel;
										UnityEngine.Object obj28 = extendLabel;
										if (flag52)
										{
											((_003C_003Ec__DisplayClass129_0)(object)obj28)._003CStart_003Eb__1();
											throw obj29;
										}
									}
									if (array2.Length > 4)
									{
										obj = (UnityEngine.Object)(array2 + 64);
										array2[4] = extendLabel;
										bool flag53 = (object)peekAwarenessText == null;
										num3 = (nint)extendLabel;
										if (!flag53)
										{
											object obj30 = array2;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2503 @ rdx_v130+40]");
											num3 = 0;
											((_003C_003Ec__DisplayClass129_0)(object)peekAwarenessText)._003CStart_003Eb__1();
											bool flag54 = obj31 == null;
											obj = peekAwarenessText;
											UnityEngine.Object obj32 = peekAwarenessText;
											if (flag54)
											{
												((_003C_003Ec__DisplayClass129_0)(object)obj32)._003CStart_003Eb__1();
												throw obj33;
											}
										}
										if (array2.Length > 5)
										{
											obj = (UnityEngine.Object)(array2 + 72);
											array2[5] = peekAwarenessText;
											bool flag55 = (object)quitTitle == null;
											num3 = (nint)peekAwarenessText;
											if (!flag55)
											{
												object obj34 = array2;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2529 @ rdx_v128+40]");
												num3 = 0;
												((_003C_003Ec__DisplayClass129_0)(object)quitTitle)._003CStart_003Eb__1();
												bool flag56 = obj35 == null;
												obj = quitTitle;
												UnityEngine.Object obj36 = quitTitle;
												if (flag56)
												{
													((_003C_003Ec__DisplayClass129_0)(object)obj36)._003CStart_003Eb__1();
													throw obj37;
												}
											}
											if (array2.Length > 6)
											{
												obj = (UnityEngine.Object)(array2 + 80);
												array2[6] = quitTitle;
												bool flag57 = (object)quitBody == null;
												num3 = (nint)quitTitle;
												if (!flag57)
												{
													object obj38 = array2;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2555 @ rdx_v126+40]");
													num3 = 0;
													((_003C_003Ec__DisplayClass129_0)(object)quitBody)._003CStart_003Eb__1();
													bool flag58 = obj39 == null;
													obj = quitBody;
													UnityEngine.Object obj40 = quitBody;
													if (flag58)
													{
														((_003C_003Ec__DisplayClass129_0)(object)obj40)._003CStart_003Eb__1();
														throw obj41;
													}
												}
												if (array2.Length > 7)
												{
													obj = (UnityEngine.Object)(array2 + 88);
													array2[7] = quitBody;
													UnityEngine.Object obj42 = null;
													num3 = (nint)quitBody;
													UnityEngine.Object obj43 = null;
													while ((nint)obj43 < array2.Length)
													{
														if ((nint)obj42 < array2.Length)
														{
															LockerTexts.ApplyFont(array2[(object)obj42]);
															obj42 = (UnityEngine.Object)(obj42 + 1);
															num3 = unchecked((nint)null);
															obj43 = obj42;
															obj = array2[(object)obj42];
															continue;
														}
														goto IL_1bd2;
													}
													Text[] array3 = logLines;
													bool flag59 = logLines == null;
													num = num3;
													UnityEngine.Object obj44 = null;
													UnityEngine.Object obj45 = null;
													UnityEngine.Object obj46 = obj;
													if (flag59)
													{
														break;
													}
													while ((nint)obj45 < array3.Length)
													{
														bool flag60 = (nint)obj44 >= array3.Length;
														obj = obj46;
														if (!flag60)
														{
															LockerTexts.ApplyFont(array3[(object)obj44]);
															obj44 = (UnityEngine.Object)(obj44 + 1);
															num3 = unchecked((nint)null);
															obj45 = obj44;
															obj46 = array3[(object)obj44];
															continue;
														}
														goto IL_1bd2;
													}
													SetUpExtendButton();
													Text[] array4 = new Text[5];
													bool flag61 = array4 == null;
													num = 5;
													obj = (UnityEngine.Object)(object)typeof(Text[]);
													if (flag61)
													{
														break;
													}
													bool flag62 = (object)statusText == null;
													num3 = 5;
													obj = (UnityEngine.Object)(object)typeof(Text[]);
													if (!flag62)
													{
														object obj47 = array4;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2637 @ rdx_v122+40]");
														num3 = 0;
														((_003C_003Ec__DisplayClass129_0)(object)statusText)._003CStart_003Eb__1();
														bool flag63 = obj48 == null;
														obj = statusText;
														UnityEngine.Object obj49 = statusText;
														if (flag63)
														{
															((_003C_003Ec__DisplayClass129_0)(object)obj49)._003CStart_003Eb__1();
															throw obj50;
														}
													}
													if (array4.Length > 0)
													{
														obj = (UnityEngine.Object)(array4 + 32);
														array4[0] = statusText;
														bool flag64 = (object)awarenessText == null;
														num3 = (nint)statusText;
														if (!flag64)
														{
															object obj51 = array4;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2662 @ rdx_v120+40]");
															num3 = 0;
															((_003C_003Ec__DisplayClass129_0)(object)awarenessText)._003CStart_003Eb__1();
															bool flag65 = obj52 == null;
															obj = awarenessText;
															UnityEngine.Object obj53 = awarenessText;
															if (flag65)
															{
																((_003C_003Ec__DisplayClass129_0)(object)obj53)._003CStart_003Eb__1();
																throw obj54;
															}
														}
														if (array4.Length > 1)
														{
															obj = (UnityEngine.Object)(array4 + 40);
															array4[1] = awarenessText;
															bool flag66 = (object)peekAwarenessText == null;
															num3 = (nint)awarenessText;
															if (!flag66)
															{
																object obj55 = array4;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2688 @ rdx_v118+40]");
																num3 = 0;
																((_003C_003Ec__DisplayClass129_0)(object)peekAwarenessText)._003CStart_003Eb__1();
																bool flag67 = obj56 == null;
																obj = peekAwarenessText;
																UnityEngine.Object obj57 = peekAwarenessText;
																if (flag67)
																{
																	((_003C_003Ec__DisplayClass129_0)(object)obj57)._003CStart_003Eb__1();
																	throw obj58;
																}
															}
															if (array4.Length > 2)
															{
																obj = (UnityEngine.Object)(array4 + 48);
																array4[2] = peekAwarenessText;
																bool flag68 = (object)extendLabel == null;
																num3 = (nint)peekAwarenessText;
																if (!flag68)
																{
																	object obj59 = array4;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2714 @ rdx_v116+40]");
																	num3 = 0;
																	((_003C_003Ec__DisplayClass129_0)(object)extendLabel)._003CStart_003Eb__1();
																	bool flag69 = obj60 == null;
																	obj = extendLabel;
																	UnityEngine.Object obj61 = extendLabel;
																	if (flag69)
																	{
																		((_003C_003Ec__DisplayClass129_0)(object)obj61)._003CStart_003Eb__1();
																		throw obj62;
																	}
																}
																if (array4.Length > 3)
																{
																	obj = (UnityEngine.Object)(array4 + 56);
																	array4[3] = extendLabel;
																	bool flag70 = (object)_extendCost == null;
																	num3 = (nint)extendLabel;
																	if (!flag70)
																	{
																		object obj63 = array4;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2740 @ rdx_v114+40]");
																		num3 = 0;
																		((_003C_003Ec__DisplayClass129_0)(object)_extendCost)._003CStart_003Eb__1();
																		bool flag71 = obj64 == null;
																		obj = _extendCost;
																		UnityEngine.Object obj65 = _extendCost;
																		if (flag71)
																		{
																			((_003C_003Ec__DisplayClass129_0)(object)obj65)._003CStart_003Eb__1();
																			throw obj66;
																		}
																	}
																	if (array4.Length > 4)
																	{
																		obj = (UnityEngine.Object)(array4 + 64);
																		array4[4] = _extendCost;
																		UnityEngine.Object obj67 = null;
																		num3 = (nint)_extendCost;
																		UnityEngine.Object obj68 = null;
																		while ((nint)obj68 < array4.Length)
																		{
																			if ((nint)obj67 < array4.Length)
																			{
																				FitOneLine fitOneLine = FitOneLine.Add(array4[(object)obj67]);
																				obj67 = (UnityEngine.Object)(obj67 + 1);
																				num3 = 14;
																				obj68 = obj67;
																				obj = array4[(object)obj67];
																				continue;
																			}
																			goto IL_1bd2;
																		}
																		if (!uiRoot)
																		{
																			goto IL_1b23;
																		}
																		string[] array5 = new string[2];
																		bool flag72 = array5 == null;
																		num = 2;
																		obj = (UnityEngine.Object)(object)typeof(string[]);
																		if (flag72)
																		{
																			break;
																		}
																		bool flag73 = array5.Length <= 0;
																		num3 = unchecked((nint)"DexTitle");
																		obj = (UnityEngine.Object)(object)typeof(string[]);
																		if (!flag73)
																		{
																			obj = (UnityEngine.Object)(array5 + 32);
																			array5[0] = "DexTitle";
																			bool flag74 = array5.Length <= 1;
																			num3 = unchecked((nint)"HoleSizeTitle");
																			if (!flag74)
																			{
																				obj = (UnityEngine.Object)(array5 + 40);
																				array5[1] = "HoleSizeTitle";
																				UnityEngine.Object obj69 = null;
																				num3 = unchecked((nint)"HoleSizeTitle");
																				UnityEngine.Object obj70 = null;
																				while ((nint)obj70 < array5.Length)
																				{
																					if ((nint)obj69 < array5.Length)
																					{
																						bool flag75 = (object)uiRoot == null;
																						num = num3;
																						obj = uiRoot;
																						if (flag75)
																						{
																							goto end_IL_1c15;
																						}
																						Transform transform = uiRoot.transform;
																						bool flag76 = (object)transform == null;
																						num = unchecked((nint)null);
																						obj = uiRoot;
																						if (flag76)
																						{
																							goto end_IL_1c15;
																						}
																						Transform transform2 = transform.Find(array5[(object)obj69]);
																						bool flag77 = transform2;
																						bool flag78 = !flag77;
																						num3 = unchecked((nint)null);
																						obj = transform2;
																						if (!flag78)
																						{
																							bool flag79 = (object)transform2 == null;
																							num = unchecked((nint)null);
																							obj = transform2;
																							if (flag79)
																							{
																								goto end_IL_1c15;
																							}
																							Text component = transform2.GetComponent<Text>();
																							FitOneLine fitOneLine2 = FitOneLine.Add(component);
																							num3 = 14;
																							obj = component;
																						}
																						obj69 = (UnityEngine.Object)(obj69 + 1);
																						obj70 = obj69;
																						continue;
																					}
																					goto IL_1bd2;
																				}
																				goto IL_1b23;
																			}
																		}
																	}
																}
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
					goto IL_1bd2;
					continue;
					end_IL_1c15:
					break;
				}
			}
			throw new NullReferenceException();
		}

		private void ReadGameData(out RoomPhase startPhase, out int pantySeed)
		{
			//IL_0032: Expected Obj, but got I
			//IL_01c6: Expected Obj, but got I4
			//IL_0090: Expected Obj, but got I
			//IL_01f6: Expected Obj, but got I4
			//IL_0304: Invalid comparison between I and F4
			//IL_00c6: Expected Obj, but got I
			//IL_0344: Expected Obj, but got I
			//IL_034d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0352: Expected I4, but got Unknown
			//IL_0226: Expected Obj, but got I4
			//IL_023e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0243: Expected Obj, but got Unknown
			//IL_0275: Expected Obj, but got I4
			//IL_027e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0283: Expected I4, but got Unknown
			//IL_018c: Invalid comparison between I and F4
			//IL_00fc: Expected Obj, but got I
			//IL_0114: Unknown result type (might be due to invalid IL or missing references)
			//IL_0119: Expected Obj, but got Unknown
			//IL_014b: Expected Obj, but got I4
			//IL_0154: Unknown result type (might be due to invalid IL or missing references)
			//IL_0159: Expected I4, but got Unknown
			UnityEngine.Object instance = DataManager.instance;
			int value;
			if (DataManager.instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v68 @ rbp_v1 (UnityEngine.Object)+28]");
				object obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+14C]");
				bool flag = (nint)0 > (nint)5;
				int value__ = 0;
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+14C]");
					value__ = 0;
				}
				startPhase.value__ = value__;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+1C]");
				object obj2 = -3;
				bool season;
				if ((nint)obj2 > 2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+1C]");
					object obj3 = -6;
					if ((nint)obj3 > 2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+1C]");
						object obj4 = -9;
						bool flag2 = (nint)obj4 < 2;
						object obj5 = obj4 - 2;
						bool flag3 = obj5 == null;
						bool flag4 = !flag2;
						bool flag5 = !flag3;
						object obj6 = flag5 & flag4;
						season = (byte)(obj6 + 2) != 0;
					}
					else
					{
						season = true;
					}
				}
				else
				{
					season = false;
				}
				_season = (season ? 1 : 0);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+20]");
				bool aloneDay = LockerFlow.IsAloneDay(0);
				_aloneDay = aloneDay;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+68]");
				bool flag6 = !(0f < sitMinSM);
				bool smSit = true;
				if (!flag6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+6C]");
					bool flag7 = 0f < sitMinSM;
					smSit = !flag7;
				}
				_smSit = smSit;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v113 @ rbp_v5+24]");
				object obj7 = (nint)0 * (nint)7919;
				value = obj7 + 17;
			}
			else
			{
				startPhase.value__ = (int)testStartPhase;
				object obj8 = testMonth - 3;
				int season2;
				if ((nint)obj8 > 2)
				{
					object obj9 = testMonth - 6;
					if ((nint)obj9 > 2)
					{
						object obj10 = testMonth - 9;
						bool flag8 = (nint)obj10 < 2;
						object obj11 = obj10 - 2;
						bool flag9 = obj11 == null;
						bool flag10 = !flag8;
						bool flag11 = !flag9;
						object obj12 = flag11 & flag10;
						season2 = obj12 + 2;
					}
					else
					{
						season2 = 1;
					}
				}
				else
				{
					season2 = 0;
				}
				_aloneDay = testAloneDay;
				_smSit = testSitSM;
				_season = season2;
				value = Environment.TickCount;
			}
			pantySeed.m_value = value;
		}

		private static int SeasonOf(int month)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_003c: Expected Obj, but got I4
			//IL_0087: Expected Obj, but got I4
			//IL_009d: Unknown result type (might be due to invalid IL or missing references)
			//IL_00a2: Expected I4, but got Unknown
			//IL_0102: Expected Obj, but got I4
			//IL_010b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0110: Expected I4, but got Unknown
			object obj = month - 3;
			if ((nint)obj > 2)
			{
				object obj2 = month - 6;
				if ((nint)obj2 > 2)
				{
					if (month >= 9)
					{
						object obj3 = month - 11;
						int num = month ^ 0xB;
						int num2 = month ^ obj3;
						int num3 = num & num2;
						bool flag = num3 < 0;
						bool flag2 = (nint)obj3 < 0;
						bool flag3 = obj3 == null;
						bool flag4 = flag2 == flag;
						bool flag5 = !flag3;
						object obj4 = flag5 & flag4;
						return obj4 + 2;
					}
					return 3;
				}
				return 1;
			}
			return 0;
		}

		private void BuildTurns(RoomPhase start)
		{
			//IL_014d: Expected Obj, but got I4
			//IL_00dc: Expected VT, but got I4
			//IL_00e5: Unknown result type (might be due to invalid IL or missing references)
			//IL_00ea: Expected Obj, but got Unknown
			List<Turn> turns = _turns;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rcx_v2 (System.Collections.Generic.List`1<LockerMiniGame.ChangingRoomManager+Turn>)+1C]");
			_ = (nint)0 + (nint)1;
			_ = 0;
			bool flag = start > RoomPhase.Close;
			RoomPhase roomPhase = start;
			if (flag)
			{
				return;
			}
			do
			{
				RoomPhase roomPhase2;
				switch (roomPhase)
				{
				case RoomPhase.Undress:
					roomPhase2 = roomPhase;
					break;
				case RoomPhase.Naked:
				{
					bool flag2 = !_aloneDay;
					bool flag3 = !flag2;
					roomPhase2 = (RoomPhase)((flag3 ? 1 : 0) + 1);
					break;
				}
				default:
					roomPhase2 = RoomPhase.Prep;
					break;
				}
				object obj = 0;
				do
				{
					_turns.Add((Turn)roomPhase);
					obj++;
				}
				while ((nint)obj < (nint)roomPhase2);
				roomPhase++;
			}
			while (roomPhase <= RoomPhase.Close);
		}

		[IteratorStateMachine(typeof(_003CFirstTurn_003Ed__133))]
		private IEnumerator FirstTurn()
		{
			_003CFirstTurn_003Ed__133 obj = new _003CFirstTurn_003Ed__133(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private void BeginTurn(int index)
		{
			//IL_02f7: Expected I4, but got I8
			//IL_0023: Expected I4, but got VT
			//IL_0048: Expected I4, but got VT
			//IL_0062: Expected I, but got Obj
			//IL_008c: Expected I4, but got VT
			//IL_00b1: Expected I4, but got VT
			//IL_00cb: Expected I, but got Obj
			//IL_010b: Expected I, but got Obj
			//IL_0362: Expected I, but got Obj
			//IL_0375: Expected I4, but got Obj
			//IL_01ce: Expected I, but got Obj
			//IL_01df: Expected I4, but got Obj
			//IL_0295: Expected I, but got Obj
			//IL_029d: Expected I4, but got Obj
			//IL_02a6: Expected I4, but got Obj
			//IL_0212: Expected I, but got Obj
			//IL_0240: Expected I, but got Obj
			//IL_0248: Expected I4, but got Obj
			int num = closedDelta;
			int turnIndex = default;
			_turnIndex = turnIndex;
			_selected = -1;
			_freeCloseUsed = false;
			if (_deltas != null)
			{
				int[] array = default;
				array[0] = closedDelta;
				num = (int)delta50;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (LockerMiniGame.ChangingRoomManager)+40]");
				turnIndex = (int)((nint)0 + (nint)1);
				int num2 = UnityEngine.Random.Range((int)delta50, turnIndex);
				bool flag = _deltas == null;
				nint num3 = unchecked((nint)null);
				if (!flag)
				{
					int[] array2 = default;
					array2[1] = num2;
					num = (int)delta70;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (LockerMiniGame.ChangingRoomManager)+48]");
					turnIndex = (int)((nint)0 + (nint)1);
					int num4 = UnityEngine.Random.Range((int)delta70, turnIndex);
					bool flag2 = _deltas == null;
					num3 = unchecked((nint)null);
					if (!flag2)
					{
						int[] array3 = default;
						array3[2] = num4;
						num = delta100;
						bool flag3 = _deltas == null;
						num3 = unchecked((nint)null);
						if (!flag3)
						{
							int[] array4 = default;
							array4[3] = delta100;
							if (!statusText)
							{
								goto IL_0328;
							}
							object[] array5 = new object[1];
							bool flag4 = _turns == null;
							num3 = unchecked((nint)null);
							turnIndex = 1;
							num = (int)_turns;
							if (!flag4)
							{
								Turn turn = _turns[_turnIndex];
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C19]");
								if ((nint)0 == 0)
								{
									_ = 1;
								}
								int num5 = default;
								string text = num5.ToString();
								string text2 = "locker.stage" + text;
								string text3 = LockerTexts.Get(text2);
								bool flag5 = array5 == null;
								num3 = unchecked((nint)null);
								turnIndex = 0;
								num = (int)text2;
								if (!flag5)
								{
									if (text3 != null)
									{
										nint num6 = (nint)array5;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v434 @ rdx_v22 (Il2CppClass<System.Object[]>)+40]");
										turnIndex = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj = default;
										bool flag6 = obj == null;
										num3 = unchecked((nint)null);
										num = (int)text3;
										if (flag6)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											object obj2 = default;
											throw obj2;
										}
									}
									array5[0] = text3;
									string text4 = LockerTexts.Format("room.status.arin", array5);
									bool flag7 = (object)statusText == null;
									num3 = unchecked((nint)null);
									turnIndex = (int)array5;
									num = (int)"room.status.arin";
									if (!flag7)
									{
										statusText.text = text4;
										goto IL_0328;
									}
								}
							}
						}
					}
				}
			}
			throw new NullReferenceException();
			IL_0328:
			_awarenessTarget = _awareness;
			_state = State.Select;
			UpdateSizeUI();
			RefreshAwarenessText();
		}

		public void SelectSize(int k)
		{
			if (_state == State.Select)
			{
				_selected = k;
				Play(sfxSelect);
				UpdateSizeUI();
				RefreshAwarenessText();
			}
		}

		public void Peek()
		{
			if (_state == State.Select && _selected >= 0)
			{
				_003CPeekRoutine_003Ed__137 obj = new _003CPeekRoutine_003Ed__137(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003CPeekRoutine_003Ed__137))]
		private IEnumerator PeekRoutine()
		{
			_003CPeekRoutine_003Ed__137 obj = new _003CPeekRoutine_003Ed__137(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public void AskQuit()
		{
			if (_state == State.Select && quitRoot != null)
			{
				Play(sfxSelect);
				_state = State.Busy;
				if ((bool)quitTitle)
				{
					string text = LockerTexts.Get("locker.quit.title");
					quitTitle.text = text;
				}
				if ((bool)quitBody)
				{
					string text2 = LockerTexts.Get("room.quit.body");
					quitBody.text = text2;
				}
				quitRoot.SetActive(value: true);
			}
		}

		private void CloseQuit()
		{
			Play(sfxSelect);
			if ((bool)quitRoot)
			{
				quitRoot.SetActive(value: false);
			}
			_state = State.Select;
			UpdateSizeUI();
		}

		private void QuitNow()
		{
			if (_state != State.Finished)
			{
				Play(sfxSelect);
				if ((bool)quitRoot)
				{
					quitRoot.SetActive(value: false);
				}
				StopAllCoroutines();
				_003CEndGame_003Ed__172 obj = new _003CEndGame_003Ed__172(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				Coroutine coroutine = StartCoroutine(obj);
			}
		}

		[IteratorStateMachine(typeof(_003CWarningRoutine_003Ed__141))]
		private IEnumerator WarningRoutine()
		{
			_003CWarningRoutine_003Ed__141 obj = new _003CWarningRoutine_003Ed__141(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CRestInTurn_003Ed__142))]
		private IEnumerator RestInTurn()
		{
			_003CRestInTurn_003Ed__142 obj = new _003CRestInTurn_003Ed__142(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CClosedTurn_003Ed__143))]
		private IEnumerator ClosedTurn()
		{
			_003CClosedTurn_003Ed__143 obj = new _003CClosedTurn_003Ed__143(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003COpenTurn_003Ed__144))]
		private IEnumerator OpenTurn(int size)
		{
			_003COpenTurn_003Ed__144 obj = new _003COpenTurn_003Ed__144(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.size = size;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CNormalPeek_003Ed__145))]
		private IEnumerator NormalPeek()
		{
			_003CNormalPeek_003Ed__145 obj = new _003CNormalPeek_003Ed__145(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe void SetUpExtendButton()
		{
			//IL_007a: Expected I, but got Obj
			//IL_00b4: Expected I, but got Obj
			//IL_0768: Expected I, but got Obj
			//IL_0879: Expected Obj, but got I
			//IL_0176: Expected I, but got VT
			//IL_01b2: Expected I, but got Obj
			//IL_0200: Expected I, but got VT
			//IL_023e: Expected I, but got Obj
			//IL_0270: Expected I, but got Obj
			//IL_02b9: Expected I, but got Obj
			//IL_0305: Expected I, but got Obj
			//IL_0348: Expected I, but got Obj
			//IL_07e4: Expected I, but got Obj
			//IL_03cc: Expected I, but got VT
			//IL_040b: Expected I, but got Obj
			//IL_04a5: Expected I, but got Obj
			//IL_0462: Expected I, but got Obj
			//IL_04f1: Expected I4, but got Obj
			//IL_0508: Expected I, but got Obj
			//IL_0596: Expected I, but got Obj
			//IL_05bb: Expected Obj, but got I
			//IL_084c: Expected Obj, but got I
			//IL_065b: Expected I, but got Obj
			//IL_0693: Expected I, but got Obj
			//IL_06c4: Expected I, but got Obj
			if (!extendButton || !extendLabel)
			{
				return;
			}
			Component component = extendButton;
			bool flag = (object)extendButton == null;
			nint num = unchecked((nint)null);
			NullReferenceException original;
			int num6;
			nint num2;
			if (!flag)
			{
				Transform transform = extendButton.transform;
				bool flag2 = (object)transform == null;
				num = (nint)typeof(RectTransform);
				if (!flag2)
				{
					bool flag3 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform2 = null;
					if (!flag3)
					{
						transform2 = transform;
					}
					bool flag4 = (object)transform2 == null;
					num2 = (nint)typeof(RectTransform);
					original = (NullReferenceException)(object)transform;
					if (flag4)
					{
						goto IL_086c;
					}
					Rect rect = ((RectTransform)transform2).rect;
					float num3 = extendButtonHeight - rect.height;
					Vector2 vector = default;
					if (!(0f < num3))
					{
						Vector2 sizeDelta = ((RectTransform)transform2).sizeDelta;
						((RectTransform)transform2).sizeDelta = vector;
						Vector2 anchoredPosition = ((RectTransform)transform2).anchoredPosition;
					}
					Vector2 pivot = ((RectTransform)transform2).pivot;
					((RectTransform)transform2).anchoredPosition = vector;
					bool flag5 = (object)extendLabel == null;
					num = (nint)vector;
					component = extendLabel;
					if (!flag5)
					{
						RectTransform rectTransform = extendLabel.rectTransform;
						bool flag6 = (object)rectTransform == null;
						num = unchecked((nint)null);
						component = extendLabel;
						if (!flag6)
						{
							rectTransform.anchorMin = vector;
							rectTransform.anchorMax = vector;
							rectTransform.offsetMin = vector;
							rectTransform.offsetMax = vector;
							component = extendLabel;
							bool flag7 = (object)extendLabel == null;
							num = (nint)vector;
							if (!flag7)
							{
								GameObject gameObject = extendLabel.gameObject;
								component = extendLabel;
								bool flag8 = (object)extendLabel == null;
								num = unchecked((nint)null);
								if (!flag8)
								{
									Transform transform3 = extendLabel.transform;
									bool flag9 = (object)transform3 == null;
									num = unchecked((nint)null);
									if (!flag9)
									{
										Transform parent = transform3.parent;
										GameObject gameObject2 = UnityEngine.Object.Instantiate(gameObject, parent);
										bool flag10 = (object)gameObject2 == null;
										num = (nint)parent;
										component = (Component)(object)gameObject;
										if (!flag10)
										{
											Text text = (_extendCost = gameObject2.GetComponent<Text>());
											bool flag11 = (object)_extendCost == null;
											num = (nint)text;
											component = _extendCost;
											if (!flag11)
											{
												_extendCost.name = "Cost";
												bool flag12 = (object)_extendCost == null;
												num = unchecked((nint)"Cost");
												component = _extendCost;
												if (!flag12)
												{
													RectTransform rectTransform2 = _extendCost.rectTransform;
													nint num4 = (nint)typeof(Vector2);
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v367 @ rcx_v38 (Il2CppClass<UnityEngine.Vector2>)+B8]");
													nint num5 = 0;
													bool flag13 = (object)rectTransform2 == null;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v367 @ rcx_v38 (Il2CppClass<UnityEngine.Vector2>)+B8]");
													num = 0;
													component = (Component)(object)typeof(Vector2);
													if (!flag13)
													{
														rectTransform2.anchorMin = vector;
														rectTransform2.anchorMax = vector;
														rectTransform2.offsetMin = vector;
														rectTransform2.offsetMax = vector;
														bool flag14 = (object)_extendCost == null;
														num = (nint)vector;
														component = _extendCost;
														if (!flag14)
														{
															_extendCost.resizeTextForBestFit = false;
															bool flag15 = (object)extendLabel == null;
															num = unchecked((nint)null);
															component = extendLabel;
															if (!flag15)
															{
																if (extendLabel.resizeTextForBestFit)
																{
																	bool flag16 = (object)extendLabel == null;
																	num = unchecked((nint)null);
																	component = extendLabel;
																	if (!flag16)
																	{
																		num6 = extendLabel.resizeTextMaxSize;
																		goto IL_04d1;
																	}
																}
																else
																{
																	bool flag17 = (object)extendLabel == null;
																	num = unchecked((nint)null);
																	component = extendLabel;
																	if (!flag17)
																	{
																		num6 = extendLabel.fontSize;
																		goto IL_04d1;
																	}
																}
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
			throw new NullReferenceException();
			IL_04d1:
			float num7 = (float)num6 * 0.72f;
			int fontSize = (int)UnityEngine.Object.Instantiate((GameObject)(object)extendLabel, null);
			bool flag18 = (object)_extendCost == null;
			num2 = unchecked((nint)null);
			if (!flag18)
			{
				_extendCost.fontSize = fontSize;
				object[] array = new object[1];
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				bool flag19 = array == null;
				Vector2 vector2 = default;
				num2 = (nint)(&vector2);
				if (!flag19)
				{
					Component component2 = default;
					bool flag20 = (object)component2 == null;
					num2 = (nint)(&vector2);
					if (!flag20)
					{
						nint num8 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v972 @ rdx_v53 (Il2CppClass<System.Object[]>)+40]");
						num2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v972 @ rdx_v53 (Il2CppClass<System.Object[]>)+40]");
						GameObject gameObject3 = UnityEngine.Object.Instantiate((GameObject)(object)component2, (Transform)0);
						bool flag21 = (object)gameObject3 == null;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v972 @ rdx_v53 (Il2CppClass<System.Object[]>)+40]");
						num = 0;
						component = component2;
						if (flag21)
						{
							GameObject gameObject4 = UnityEngine.Object.Instantiate((GameObject)(object)component, (Transform)num);
							throw gameObject4;
						}
					}
					if (array.Length <= 0)
					{
						throw new IndexOutOfRangeException();
					}
					array[0] = component2;
					string text2 = LockerTexts.Format("room.button.more.cost", array);
					bool flag22 = (object)_extendCost == null;
					num2 = (nint)array;
					if (!flag22)
					{
						_extendCost.text = text2;
						bool flag23 = (object)extendButton == null;
						num2 = (nint)text2;
						if (!flag23)
						{
							GameObject gameObject5 = extendButton.gameObject;
							bool flag24 = (object)gameObject5 == null;
							num2 = unchecked((nint)null);
							if (!flag24)
							{
								EventTrigger trigger = gameObject5.AddComponent<EventTrigger>();
								Action action = () =>
								{
									_extendHover = true;
									RefreshAwarenessText();
								};
								AddTrigger(trigger, EventTriggerType.PointerEnter, action);
								Action action2 = () =>
								{
									_extendHover = false;
									RefreshAwarenessText();
								};
								AddTrigger(trigger, EventTriggerType.PointerExit, action2);
								return;
							}
						}
					}
				}
			}
			original = new NullReferenceException();
			goto IL_086c;
			IL_086c:
			GameObject gameObject6 = UnityEngine.Object.Instantiate((GameObject)(object)original, (Transform)num2);
		}

		private static void AddTrigger(EventTrigger trigger, EventTriggerType type, Action action)
		{
			// ILSpy could not decompile this member: Error decompiling @06000BF6 LockerMiniGame.ChangingRoomManager.AddTrigger: Index was outside the bounds of the array.
			// Please report the exception below,
			// along with the assembly it came from, at https://github.com/icsharpcode/ILSpy/issues/new
			// Error decompiling @06000BF6 LockerMiniGame.ChangingRoomManager.AddTrigger
			// in assembly "Assembly-CSharp"
			//  ---> System.IndexOutOfRangeException: Index was outside the bounds of the array.
			//    at Internal.Runtime.CompilerHelpers.ThrowHelpers.ThrowIndexOutOfRangeException() in offset 5
			//    at ICSharpCode.Decompiler.Util.BitSet.get_Item(Int32 index) in BitSet.cs:line 65
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadBlock(ImportedBlock block, CancellationToken cancellationToken) in ILReader.cs:line 567
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadInstructions(CancellationToken cancellationToken) in ILReader.cs:line 506
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadIL(MethodDefinitionHandle method, MethodBodyBlock body, GenericContext genericContext, ILFunctionKind kind, CancellationToken cancellationToken) in ILReader.cs:line 726
			//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.TransformDelegateConstruction(ILInstruction value, IMethod targetMethod, ILInstruction target, IType delegateType) in DelegateConstruction.cs:line 205
			//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.ICSharpCode.Decompiler.IL.Transforms.IILTransform.Run(ILFunction function, ILTransformContext context) in DelegateConstruction.cs:line 62
			//    at ICSharpCode.Decompiler.IL.ILFunction.RunTransforms(IEnumerable`1 transforms, ILTransformContext context) in ILFunction.cs:line 421
			//    at ICSharpCode.Decompiler.CSharp.CSharpDecompiler.DecompileBody(IMethod method, EntityDeclaration entityDecl, DecompileRun decompileRun, ITypeResolveContext decompilationContext, ExtensionInfo extensionInfo) in CSharpDecompiler.cs:line 2459
			// -- continuing with outer exception (ICSharpCode.Decompiler.DecompilerException) --
			// 
		}

		[IteratorStateMachine(typeof(_003CPeekLogs_003Ed__148))]
		private IEnumerator PeekLogs(Turn turn)
		{
			_003CPeekLogs_003Ed__148 obj = new _003CPeekLogs_003Ed__148(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.turn = turn;
			return obj;
		}

		public void ExtendPeek()
		{
			//IL_0044: Expected Obj, but got I4
			//IL_00d7: Invalid comparison between VT and I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6BFE]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (!(0f < _peekLeft))
			{
				return;
			}
			object obj = _awareness + extendCost;
			float num;
			if ((nint)obj < warnAt)
			{
				_awarenessTarget = (_awareness += extendCost);
				Turn turn = _turns[_turnIndex];
				if (peekSecondsByPhase != null)
				{
					float[] array = peekSecondsByPhase;
					if (turn < (object)array.Length)
					{
						num = array[turn];
						goto IL_0161;
					}
				}
				num = 5f;
				goto IL_0161;
			}
			string line = LockerTexts.Get("room.log.toorisky");
			AddLog(line);
			return;
			IL_0161:
			float num2 = (_peekLeft = num + _peekLeft);
			float peekTotal = _peekTotal;
			if (_peekTotal < num2)
			{
				peekTotal = num2;
			}
			_peekTotal = peekTotal;
			Play(sfxExtend);
		}

		[IteratorStateMachine(typeof(_003CExtraNakedAction_003Ed__150))]
		private IEnumerator ExtraNakedAction(int step)
		{
			_003CExtraNakedAction_003Ed__150 obj = new _003CExtraNakedAction_003Ed__150(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.step = step;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CSitOnChair_003Ed__153))]
		private IEnumerator SitOnChair()
		{
			_003CSitOnChair_003Ed__153 obj = new _003CSitOnChair_003Ed__153(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CSitHintLog_003Ed__154))]
		private IEnumerator SitHintLog()
		{
			_003CSitHintLog_003Ed__154 obj = new _003CSitHintLog_003Ed__154(0);
			if (obj != null)
			{
				obj._003C_003E4__this = this;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CHoldPeek_003Ed__155))]
		private IEnumerator HoldPeek(float seconds)
		{
			_003CHoldPeek_003Ed__155 obj = new _003CHoldPeek_003Ed__155(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.seconds = seconds;
			return obj;
		}

		private void TickPeek()
		{
			//IL_00fb: Expected F4, but got I4
			//IL_00ab: Expected F4, but got I4
			float deltaTime = Time.deltaTime;
			float num = _peekLeft - deltaTime;
			bool flag = !(0f < num);
			float peekLeft = 0f;
			if (!flag)
			{
				peekLeft = num;
			}
			_peekLeft = peekLeft;
			if (!peekTimeFill)
			{
				return;
			}
			bool flag2 = !(0.01f < _peekTotal);
			float num2 = 0.01f;
			if (!flag2)
			{
				num2 = _peekTotal;
			}
			float num3 = _peekLeft / num2;
			if (!(0f > num3))
			{
				if (num3 > 1f)
				{
					num3 = 1f;
				}
			}
			else
			{
				num3 = 0f;
			}
			peekTimeFill.fillAmount = num3;
		}

		private void ShowSit(int pose, int eye, int mouth, bool blush)
		{
			//IL_0033: Expected Obj, but got I4
			//IL_0041: Expected I, but got Obj
			//IL_0086: Expected Obj, but got I
			//IL_00b1: Expected I, but got Obj
			//IL_010a: Expected Obj, but got I
			//IL_0270: Expected Obj, but got I4
			//IL_018e: Expected Obj, but got I
			//IL_0212: Expected Obj, but got I
			//IL_038c: Expected F4, but got I
			//IL_038c: Expected F4, but got VT
			//IL_0360: Unknown result type (might be due to invalid IL or missing references)
			//IL_0365: Expected Obj, but got Unknown
			//IL_02cf: Expected Obj, but got I4
			//IL_02e0: Expected I, but got Obj
			//IL_031c: Expected Obj, but got I4
			//IL_032d: Expected I, but got Obj
			if (_sitPose == 0)
			{
				Image[] array = new Image[4];
				bool flag = array == null;
				int num = eye;
				object obj = 4;
				nint num2 = (nint)typeof(Image[]);
				if (flag)
				{
					goto IL_039f;
				}
				if ((object)nakedStand != null)
				{
					object obj2 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v219 @ rdx_v33+40]");
					obj = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag2 = obj3 == null;
					num = eye;
					num2 = (nint)nakedStand;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Image image = default;
						throw image;
					}
				}
				array[0] = nakedStand;
				if ((object)nakedLook1 != null)
				{
					object obj4 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v366 @ rdx_v31+40]");
					object obj5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj6 = default;
					bool flag3 = obj6 == null;
					num = eye;
					Image image2 = nakedLook1;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Image image3 = default;
						throw image3;
					}
				}
				array[1] = nakedLook1;
				if ((object)nakedLook2 != null)
				{
					object obj7 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v426 @ rdx_v29+40]");
					object obj8 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj9 = default;
					bool flag4 = obj9 == null;
					num = eye;
					Image image4 = nakedLook2;
					if (flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Image image5 = default;
						throw image5;
					}
				}
				array[2] = nakedLook2;
				if ((object)sit != null)
				{
					object obj10 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v486 @ rdx_v27+40]");
					object obj11 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj12 = default;
					bool flag5 = obj12 == null;
					num = eye;
					Image image6 = sit;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj13 = default;
						throw obj13;
					}
				}
				array[3] = sit;
				num = eye;
				for (object obj14 = 0; (nint)obj14 < array.Length; obj14++)
				{
					if (!array[obj14])
					{
						continue;
					}
					bool flag6 = (object)array[obj14] == null;
					obj = 0;
					num2 = (nint)array[obj14];
					if (!flag6)
					{
						GameObject gameObject = array[obj14].gameObject;
						bool flag7 = (object)gameObject == null;
						obj = 0;
						num2 = (nint)array[obj14];
						if (!flag7)
						{
							gameObject.SetActive(value: false);
							num = 0;
							continue;
						}
					}
					goto IL_039f;
				}
				_blinkShut = false;
				Vector2 vector = blinkInterval;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (LockerMiniGame.ChangingRoomManager)+84]");
				float blinkTimer = UnityEngine.Random.Range((float)vector, 0f);
				_blinkTimer = blinkTimer;
			}
			bool sitBlush = default;
			_sitBlush = sitBlush;
			_sitPose = pose;
			_sitEye = eye;
			_sitMouth = mouth;
			ApplySitFace();
			return;
			IL_039f:
			throw new NullReferenceException();
		}

		private void HideSit()
		{
			_sitPose = 0;
			_blinkShut = false;
			ApplySitFace();
		}

		private void ApplySitFace()
		{
			//IL_036c: Expected Obj, but got I4
			//IL_033d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0342: Expected Obj, but got Unknown
			//IL_002d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0032: Expected Obj, but got Unknown
			//IL_02e1: Expected Obj, but got I4
			//IL_02e9: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ee: Expected Obj, but got Unknown
			//IL_0305: Expected Obj, but got I4
			//IL_0244: Expected I4, but got Obj
			//IL_0320: Expected I4, but got Obj
			//IL_0204: Expected Obj, but got I4
			//IL_020c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0211: Expected Obj, but got Unknown
			//IL_0228: Expected Obj, but got I4
			object obj = 1;
			Image[] array2 = default;
			do
			{
				SitPose sitPose = (((nint)obj != 1) ? sit2 : sit1);
				if (sitPose != null)
				{
					object obj2 = _sitPose - obj;
					bool flag = obj2 == null;
					SetActive(sitPose.body, flag);
					bool flag2 = _sitPose == (nint)obj && _sitBlush;
					Image blush = sitPose.blush;
					bool flag3 = !flag2;
					bool flag4 = !flag3;
					SetActive(sitPose.blush, flag4);
					SetActive(sitPose.eyebrow, flag);
					bool flag5 = _sitPose == (nint)obj && _blinkShut;
					Image eyeClosed = sitPose.eyeClosed;
					bool flag6 = !flag5;
					bool flag7 = !flag6;
					SetActive(sitPose.eyeClosed, flag7);
					bool flag8 = sitPose.eyes == null;
					Image[] array = array2;
					if (!flag8)
					{
						flag5 = false;
						while (true)
						{
							Image[] eyes = sitPose.eyes;
							bool flag9 = (flag5 ? 1 : 0) >= eyes.Length;
							array = eyes;
							if (flag9)
							{
								break;
							}
							blush = eyes[flag5 ? 1u : 0u];
							if (_sitPose == (nint)obj && !_blinkShut)
							{
								object obj3 = _sitEye - 1;
								object obj4 = flag5 - obj3;
								bool flag10 = obj4 == null;
								eyeClosed = (Image)flag10;
							}
							else
							{
								eyeClosed = null;
							}
							SetActive(blush, (byte)(int)eyeClosed != 0);
							flag5 = (byte)((flag5 ? 1u : 0u) + 1u) != 0;
						}
					}
					if (sitPose.mouths != null)
					{
						flag5 = false;
						while (true)
						{
							array = sitPose.mouths;
							if ((flag5 ? 1 : 0) >= array.Length)
							{
								break;
							}
							if (_sitPose != (nint)obj)
							{
								eyeClosed = null;
							}
							else
							{
								object obj5 = _sitMouth - 1;
								object obj6 = flag5 - obj5;
								bool flag11 = obj6 == null;
								eyeClosed = (Image)flag11;
							}
							blush = array[flag5 ? 1u : 0u];
							SetActive(array[flag5 ? 1u : 0u], (byte)(int)eyeClosed != 0);
							flag5 = (byte)((flag5 ? 1u : 0u) + 1u) != 0;
						}
					}
				}
				obj++;
			}
			while ((nint)obj <= 2);
		}

		private void UpdateBlink()
		{
			//IL_00b2: Expected F4, but got I
			//IL_00b2: Expected F4, but got VT
			if (_sitPose == 0)
			{
				return;
			}
			float deltaTime = Time.deltaTime;
			if (!((_blinkTimer -= deltaTime) > 0f))
			{
				bool blinkShut = !_blinkShut;
				_blinkShut = blinkShut;
				float blinkTimer;
				if (!_blinkShut)
				{
					blinkTimer = blinkTime;
				}
				else
				{
					Vector2 vector = blinkInterval;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (LockerMiniGame.ChangingRoomManager)+84]");
					blinkTimer = UnityEngine.Random.Range((float)vector, 0f);
				}
				_blinkTimer = blinkTimer;
				ApplySitFace();
				if (_blinkShut)
				{
					int num = EditorBlinkCount + 1;
					EditorBlinkCount = num;
				}
			}
		}

		[Conditional("UNITY_EDITOR")]
		private void EditorNote(string what)
		{
			List<string> editorTimeline = EditorTimeline;
			if (editorTimeline._size > 300)
			{
				editorTimeline.RemoveAt(0);
			}
			List<object> editorTimeline2 = (List<object>)(object)EditorTimeline;
			float time = Time.time;
			float num = default;
			string text = num.ToString("0.00");
			string text2 = text.PadLeft(6);
			string text3 = text2 + " s   " + what;
			int version = editorTimeline2._version + 1;
			editorTimeline2._version = version;
			object[] items = editorTimeline2._items;
			if (editorTimeline2._size >= items.Length)
			{
				editorTimeline2.AddWithResize((object)text3);
				return;
			}
			int size = editorTimeline2._size + 1;
			editorTimeline2._size = size;
			int num2 = default;
			items[num2] = text3;
		}

		[IteratorStateMachine(typeof(_003CEndGame_003Ed__172))]
		private IEnumerator EndGame()
		{
			_003CEndGame_003Ed__172 obj = new _003CEndGame_003Ed__172(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private void Update()
		{
			//IL_0098: Expected F4, but got I
			//IL_0098: Expected F4, but got VT
			//IL_0169: Expected Obj, but got I4
			//IL_027a: Unknown result type (might be due to invalid IL or missing references)
			//IL_027f: Expected I4, but got Unknown
			//IL_0184: Expected Obj, but got I8
			if (_sitPose != 0)
			{
				float deltaTime = Time.deltaTime;
				if (!((_blinkTimer -= deltaTime) > 0f))
				{
					bool blinkShut = !_blinkShut;
					_blinkShut = blinkShut;
					float blinkTimer;
					if (!_blinkShut)
					{
						blinkTimer = blinkTime;
					}
					else
					{
						Vector2 vector = blinkInterval;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (LockerMiniGame.ChangingRoomManager)+84]");
						blinkTimer = UnityEngine.Random.Range((float)vector, 0f);
					}
					_blinkTimer = blinkTimer;
					ApplySitFace();
					if (_blinkShut)
					{
						int num = EditorBlinkCount + 1;
						EditorBlinkCount = num;
					}
				}
			}
			if (_shownAwareness != _awarenessTarget)
			{
				float deltaTime2 = Time.deltaTime;
				if (!((_tickTimer = deltaTime2 + _tickTimer) < awarenessTickTime))
				{
					while (_shownAwareness != _awarenessTarget)
					{
						float tickTimer = _tickTimer - awarenessTickTime;
						_tickTimer = tickTimer;
						bool flag = _shownAwareness < _awarenessTarget;
						object obj = 1;
						if (!flag)
						{
							obj = 4294967295L;
						}
						int shownAwareness = _shownAwareness + obj;
						_shownAwareness = shownAwareness;
						if ((bool)sfxAwarenessTick && (bool)_sfx)
						{
							_sfx.PlayOneShot(sfxAwarenessTick, 0.5f);
						}
						if (_tickTimer < awarenessTickTime)
						{
							break;
						}
					}
				}
				RefreshAwarenessText();
			}
			else
			{
				_tickTimer = 0f;
			}
		}

		private unsafe void RefreshAwarenessText()
		{
			//IL_001c: Expected Obj, but got Ref
			//IL_002c: Expected Obj, but got I
			//IL_0042: Expected I, but got Obj
			//IL_0052: Expected Obj, but got I
			//IL_00f4: Expected Obj, but got I4
			//IL_046f: Expected I, but got Obj
			//IL_047f: Expected Obj, but got I
			//IL_019d: Expected Obj, but got I
			//IL_01c4: Expected Obj, but got I4
			//IL_01cc: Expected Obj, but got Ref
			//IL_0574: Expected Obj, but got I4
			//IL_01f1: Expected Obj, but got Ref
			//IL_0284: Expected Obj, but got I4
			//IL_0207: Expected I, but got Obj
			//IL_0217: Expected Obj, but got I
			//IL_0241: Expected Obj, but got I4
			//IL_0251: Expected Obj, but got I
			//IL_0645: Unknown result type (might be due to invalid IL or missing references)
			//IL_064a: Expected I4, but got Unknown
			//IL_02c8: Expected Obj, but got I4
			//IL_05e5: Expected I, but got Obj
			//IL_05f5: Expected Obj, but got I
			//IL_0617: Expected Obj, but got I4
			//IL_0302: Expected Obj, but got I4
			//IL_0686: Expected I, but got Obj
			//IL_0696: Expected Obj, but got I
			//IL_06b8: Expected Obj, but got I4
			//IL_06c1: Expected Obj, but got I4
			//IL_0328: Expected Obj, but got I4
			//IL_0340: Unknown result type (might be due to invalid IL or missing references)
			//IL_0345: Expected I4, but got Unknown
			//IL_0377: Expected Obj, but got I4
			//IL_040a: Expected Obj, but got I4
			//IL_038d: Expected I, but got Obj
			//IL_039d: Expected Obj, but got I
			//IL_03c7: Expected Obj, but got I4
			//IL_03d7: Expected Obj, but got I
			object[] array = new object[1];
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string text = default;
			bool flag = text == null;
			object obj = default;
			string text2 = (string)(&obj);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
			string text3 = (string)0;
			if (!flag)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v71 @ rdx_v58 (Il2CppClass<System.Object[]>)+40]");
				text2 = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj2 = default;
				bool flag2 = obj2 == null;
				text3 = text;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					string text4 = default;
					throw text4;
				}
			}
			string text5;
			Text text6;
			string text16;
			object obj3;
			if (array.Length > 0)
			{
				array[0] = text;
				text5 = LockerTexts.Format("room.status.awareness", array);
				bool flag3 = awarenessText;
				bool flag4 = !flag3;
				obj3 = 0;
				if (!flag4)
				{
					if (_state == State.Select && _selected >= 0)
					{
						int[] deltas = _deltas;
						text6 = awarenessText;
						if (_selected < deltas.Length)
						{
							object[] array2 = new object[2];
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829B3678]");
							string text7 = (string)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
							bool flag5 = array2 == null;
							obj3 = 0;
							int shownAwareness = default;
							string text8 = (string)(&shownAwareness);
							if (!flag5)
							{
								string text9 = default;
								bool flag6 = text9 == null;
								text8 = (string)(&shownAwareness);
								if (!flag6)
								{
									nint num2 = (nint)array2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v844 @ rdx_v56 (Il2CppClass<System.Object[]>)+40]");
									text8 = (string)0;
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
									object obj4 = default;
									bool flag7 = obj4 == null;
									text7 = text9;
									obj3 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v844 @ rdx_v56 (Il2CppClass<System.Object[]>)+40]");
									text2 = (string)0;
									text3 = text9;
									if (flag7)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
										string text10 = default;
										throw text10;
									}
								}
								bool flag8 = array2.Length <= 0;
								obj3 = 0;
								if (!flag8)
								{
									array2[0] = text9;
									text7 = (string)(object)_deltas;
									bool flag9 = _deltas == null;
									obj3 = 0;
									text8 = text9;
									if (flag9)
									{
										goto IL_079a;
									}
									int selected = _selected;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v582 @ rcx_v52 (System.String)+18]");
									bool flag10 = (nint)selected >= (nint)0;
									obj3 = 0;
									text8 = text9;
									if (!flag10)
									{
										object obj5 = _selected * 4;
										object obj6 = (object)_deltas + obj5;
										int num3 = obj6 + 32;
										string text11 = ((int*)num3)->ToString("+0;-0;+0");
										bool flag11 = text11 == null;
										text8 = "+0;-0;+0";
										text7 = (string)num3;
										if (!flag11)
										{
											nint num4 = (nint)array2;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v990 @ rdx_v54 (Il2CppClass<System.Object[]>)+40]");
											text8 = (string)0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj7 = default;
											bool flag12 = obj7 == null;
											text7 = text11;
											obj3 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v990 @ rdx_v54 (Il2CppClass<System.Object[]>)+40]");
											string text12 = (string)0;
											string text13 = text11;
											if (flag12)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												string text14 = default;
												throw text14;
											}
										}
										bool flag13 = array2.Length <= 1;
										obj3 = 0;
										if (!flag13)
										{
											array2[1] = text11;
											string text15 = LockerTexts.Format("room.status.awareness.preview", array2);
											shownAwareness = _shownAwareness;
											text16 = text15;
											goto IL_0467;
										}
									}
								}
								throw new IndexOutOfRangeException();
							}
							goto IL_079a;
						}
					}
					else
					{
						text6 = awarenessText;
					}
					text16 = text5;
					goto IL_0467;
				}
				goto IL_0491;
			}
			throw new IndexOutOfRangeException();
			IL_0491:
			if (!peekAwarenessText)
			{
				return;
			}
			Text text17;
			string text18;
			if (_extendHover && (bool)peekUI && peekUI.activeInHierarchy)
			{
				bool flag14 = _peekLeft < 0f;
				bool flag15 = _peekLeft == 0f;
				bool flag16 = !flag14;
				bool flag17 = !flag15;
				object obj8 = flag17 & flag16;
				text17 = peekAwarenessText;
				bool flag18 = obj8 == null;
				text18 = text5;
				if (!flag18)
				{
					object[] array3 = new object[2];
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					string text19 = default;
					if (text19 != null)
					{
						nint num5 = (nint)array3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1016 @ rdx_v41 (Il2CppClass<System.Object[]>)+40]");
						string text8 = (string)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj9 = default;
						bool flag19 = obj9 == null;
						object obj10 = 0;
						string text7 = text19;
						if (flag19)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							string text20 = default;
							throw text20;
						}
					}
					array3[0] = text19;
					int num6 = this + 84;
					string text21 = ((int*)num6)->ToString("+0;-0;+0");
					if (text21 != null)
					{
						nint num7 = (nint)array3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1045 @ rdx_v39 (Il2CppClass<System.Object[]>)+40]");
						object obj11 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj12 = default;
						bool flag20 = obj12 == null;
						object obj10 = 0;
						obj3 = 0;
						string text22 = text21;
						if (flag20)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							object obj13 = default;
							throw obj13;
						}
					}
					array3[1] = text21;
					string text23 = LockerTexts.Format("room.status.awareness.preview", array3);
					text18 = text23;
				}
			}
			else
			{
				text17 = peekAwarenessText;
				text18 = text5;
			}
			text17.text = text18;
			return;
			IL_079a:
			throw new NullReferenceException();
			IL_0467:
			nint num8 = (nint)text6;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v622 @ r8_v19 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
			obj3 = 0;
			text6.text = text16;
			goto IL_0491;
		}

		private string AwarenessLog()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C0B]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (_awareness > 40)
			{
				if (_awareness > 74)
				{
					return LockerTexts.Get("room.log.aware3");
				}
				return LockerTexts.Get("room.log.aware2");
			}
			return LockerTexts.Get("room.log.aware1");
		}

		private bool DiscoverPanty()
		{
			//IL_0047: Expected Obj, but got I
			//IL_00e4: Expected Obj, but got I
			//IL_01ae: Expected Obj, but got I
			//IL_013d: Expected Obj, but got I
			//IL_009d: Expected Obj, but got I
			//IL_01ea: Expected I4, but got Obj
			//IL_01ce: Expected I4, but got I8
			int item = _pantyIndex + 1;
			UnityEngine.Object instance = DataManager.instance;
			bool flag = DataManager.instance != null;
			bool flag2 = !flag;
			List<int> list = _sessionFound;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v69 @ rsi_v1 (UnityEngine.Object)+28]");
				object obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v149 @ rax_v22+258]");
				if ((nint)0 == 0)
				{
					List<int> list2 = new List<int>();
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v69 @ rsi_v1 (UnityEngine.Object)+28]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rbx_v7+258]");
				list = (List<int>)0;
			}
			if (!list.Contains(item))
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v103 @ rbx_v3 (System.Collections.Generic.List`1<System.Int32>)+1C]");
				_ = (nint)0 + (nint)1;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v103 @ rbx_v3 (System.Collections.Generic.List`1<System.Int32>)+10]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v103 @ rbx_v3 (System.Collections.Generic.List`1<System.Int32>)+18]");
				nint num = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v165 @ rdx_v6+18]");
				if (num >= 0)
				{
					list.AddWithResize(item);
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v103 @ rbx_v3 (System.Collections.Generic.List`1<System.Int32>)+18]");
					object obj4 = (nint)0 + (nint)1;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v103 @ rbx_v3 (System.Collections.Generic.List`1<System.Int32>)+18]");
					nint num2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v165 @ rdx_v6+18]");
					if (num2 >= 0)
					{
						IndexOutOfRangeException ex = new IndexOutOfRangeException();
						return (byte)(int)ex != 0;
					}
				}
				_pendingDexPunch = _pantyIndex;
				RefreshDex(-1);
				return true;
			}
			return false;
		}

		private void RefreshDex(int highlight)
		{
			//IL_0337: Expected Obj, but got I4
			//IL_0341: Expected Obj, but got I4
			//IL_003d: Expected Obj, but got I
			//IL_0052: Expected Obj, but got I
			//IL_008c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0091: Expected I4, but got Unknown
			//IL_0307: Unknown result type (might be due to invalid IL or missing references)
			//IL_030c: Expected Obj, but got Unknown
			UnityEngine.Object instance = DataManager.instance;
			List<int> list;
			if (DataManager.instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v65 @ rbx_v1 (UnityEngine.Object)+28]");
				object obj = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rax_v47+258]");
				list = (List<int>)0;
			}
			else
			{
				list = _sessionFound;
			}
			Image[] array = dexIcons;
			object obj2 = 0;
			object obj3 = 0;
			while ((nint)obj3 < array.Length)
			{
				bool flag2;
				if (list != null)
				{
					int item = obj2 + 1;
					if (list.Contains(item))
					{
						Sprite[] array2 = pantyIcons;
						if ((nint)obj2 < array2.Length)
						{
							bool flag = array2[obj2] != null;
							flag2 = flag;
							goto IL_0346;
						}
					}
				}
				flag2 = false;
				goto IL_0346;
				IL_0346:
				Image[] array3 = dexIcons;
				if ((bool)array3[obj2])
				{
					Image[] array4 = dexIcons;
					Sprite sprite;
					if (flag2)
					{
						Sprite[] array5 = pantyIcons;
						sprite = array5[obj2];
					}
					else
					{
						sprite = null;
					}
					array4[obj2].sprite = sprite;
					Image[] array6 = dexIcons;
					array6[obj2].enabled = flag2;
					if ((nint)obj2 == highlight)
					{
						Image[] array7 = dexIcons;
						Transform tr = array7[obj2].transform;
						IEnumerator routine = Punch(tr);
						Coroutine coroutine = StartCoroutine(routine);
					}
				}
				GameObject[] array8 = dexUnknown;
				if ((nint)obj2 < array8.Length && (bool)array8[obj2])
				{
					GameObject[] array9 = dexUnknown;
					bool active = (byte)((flag2 ? 1u : 0u) ^ 1u) != 0;
					array9[obj2].SetActive(active);
				}
				array = dexIcons;
				obj2++;
				obj3 = obj2;
			}
		}

		private void ShowLockerView()
		{
			//IL_00ef: Expected I4, but got I8
			if ((bool)roomView)
			{
				roomView.SetActive(value: false);
			}
			if ((bool)lockerView)
			{
				lockerView.SetActive(value: true);
			}
			SetHole(0);
			SetKnob(0f);
			ClearLog();
			SetUIVisible(on: true);
			if (_pendingDexPunch >= 0)
			{
				RefreshDex(_pendingDexPunch);
				_pendingDexPunch = -1;
			}
		}

		private void ShowRoomView(int size)
		{
			//IL_00d8: Expected Obj, but got I4
			//IL_0148: Expected Obj, but got I4
			//IL_01b8: Expected Obj, but got I4
			//IL_023e: Invalid comparison between VT and I4
			//IL_051a: Invalid comparison between VT and I4
			//IL_053b: Expected Obj, but got I8
			//IL_0555: Expected Obj, but got I8
			//IL_0431: Expected Obj, but got I
			//IL_05a8: Unknown result type (might be due to invalid IL or missing references)
			//IL_05ad: Expected I4, but got Unknown
			//IL_05d6: Expected I, but got Obj
			//IL_0462: Expected Obj, but got I4
			if ((bool)lockerView)
			{
				lockerView.SetActive(value: false);
			}
			if ((bool)roomView)
			{
				roomView.SetActive(value: true);
			}
			if ((bool)dark50)
			{
				GameObject gameObject = dark50.gameObject;
				object obj = size - 1;
				bool active = obj == null;
				gameObject.SetActive(active);
			}
			if ((bool)dark70)
			{
				GameObject gameObject2 = dark70.gameObject;
				object obj2 = size - 2;
				bool active2 = obj2 == null;
				gameObject2.SetActive(active2);
			}
			if ((bool)dark100)
			{
				GameObject gameObject3 = dark100.gameObject;
				object obj3 = size - 3;
				bool active3 = obj3 == null;
				gameObject3.SetActive(active3);
			}
			Turn turn = _turns[_turnIndex];
			if ((bool)doorOpen)
			{
				GameObject gameObject4 = doorOpen.gameObject;
				bool flag = turn == (Turn)(object)0;
				bool active4 = !flag;
				gameObject4.SetActive(active4);
			}
			Image[] array = people;
			int num = 0;
			int num2 = 0;
			while (num < array.Length)
			{
				if ((bool)array[num2])
				{
					GameObject gameObject5 = array[num2].gameObject;
					gameObject5.SetActive(value: false);
				}
				num2++;
				num = num2;
			}
			List<int> list = new List<int>();
			Image[] array2 = people;
			int num3 = 0;
			int num4 = 0;
			while (num3 < array2.Length)
			{
				Image[] array3 = people;
				if ((bool)array3[num4])
				{
					list.Add(num4);
				}
				array2 = people;
				num4++;
				num3 = num4;
			}
			if (!_aloneDay)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v932 @ rax_v33 (System.Collections.Generic.List`1<System.Int32>)+18]");
				if ((nint)0 > (nint)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v932 @ rax_v33 (System.Collections.Generic.List`1<System.Int32>)+18]");
					object obj4 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v932 @ rax_v33 (System.Collections.Generic.List`1<System.Int32>)+18]");
					if ((nint)0 > (nint)3)
					{
						obj4 = 3;
					}
					int maxExclusive = obj4 + 1;
					int num5 = UnityEngine.Random.Range(1, maxExclusive);
					bool flag2 = num5 <= 0;
					nint num6 = unchecked((nint)null);
					int num7 = 0;
					if (!flag2)
					{
						bool flag3;
						do
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v932 @ rax_v33 (System.Collections.Generic.List`1<System.Int32>)+18]");
							int index = UnityEngine.Random.Range(0, 0);
							Image[] array4 = people;
							int num8 = list[index];
							if ((bool)array4[num8])
							{
								GameObject gameObject6 = array4[num8].gameObject;
								gameObject6.SetActive(value: true);
							}
							list.RemoveAt(index);
							num7++;
							flag3 = num7 < num5;
							num6 = 0;
						}
						while (flag3);
					}
				}
			}
			HideArin();
			if (turn <= (object)5)
			{
				object obj5 = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v599 @ rdx_v21+494AA4+v831 @ rax_v26 (LockerMiniGame.ChangingRoomManager+Turn)*4]");
				object obj6 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v605 @ rcx_v37 (should have been resolved before IL gen)");
			}
		}

		private void HideArin()
		{
			//IL_0e29: Expected Obj, but got I4
			//IL_0e32: Expected Obj, but got I4
			//IL_0154: Expected I, but got Obj
			//IL_023a: Expected Obj, but got I4
			//IL_024b: Expected Obj, but got I4
			//IL_018a: Expected I, but got Obj
			//IL_0119: Unknown result type (might be due to invalid IL or missing references)
			//IL_011e: Expected Obj, but got Unknown
			//IL_0084: Expected I, but got Obj
			//IL_03ad: Expected Obj, but got I4
			//IL_03b6: Expected Obj, but got I4
			//IL_01cd: Expected I, but got Obj
			//IL_00d5: Expected I, but got Obj
			//IL_01fc: Expected Obj, but got I4
			//IL_0201: Expected I, but got Obj
			//IL_0561: Expected Obj, but got I4
			//IL_056a: Expected Obj, but got I4
			//IL_010b: Expected Obj, but got I4
			//IL_0291: Expected I, but got Obj
			//IL_0377: Unknown result type (might be due to invalid IL or missing references)
			//IL_037c: Expected Obj, but got Unknown
			//IL_06c4: Expected Obj, but got I4
			//IL_06cd: Expected Obj, but got I4
			//IL_02d5: Expected I, but got Obj
			//IL_042d: Expected I, but got Obj
			//IL_0513: Unknown result type (might be due to invalid IL or missing references)
			//IL_0518: Expected Obj, but got Unknown
			//IL_0326: Expected I, but got Obj
			//IL_0471: Expected I, but got Obj
			//IL_05a8: Expected I, but got Obj
			//IL_035c: Expected Obj, but got I4
			//IL_0361: Expected I, but got Obj
			//IL_084b: Expected Obj, but got I4
			//IL_0854: Expected Obj, but got I4
			//IL_068e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0693: Expected Obj, but got Unknown
			//IL_04c2: Expected I, but got Obj
			//IL_05ec: Expected I, but got Obj
			//IL_04f8: Expected Obj, but got I4
			//IL_04fd: Expected I, but got Obj
			//IL_0807: Unknown result type (might be due to invalid IL or missing references)
			//IL_080c: Expected Obj, but got Unknown
			//IL_063d: Expected I, but got Obj
			//IL_0a63: Expected Obj, but got I
			//IL_0772: Expected I, but got Obj
			//IL_0ae7: Expected Obj, but got I
			//IL_0673: Expected Obj, but got I4
			//IL_0678: Expected I, but got Obj
			//IL_0b6b: Expected Obj, but got I
			//IL_07c3: Expected I, but got Obj
			//IL_0cc9: Expected Obj, but got I4
			//IL_0cd2: Expected Obj, but got I4
			//IL_0bef: Expected Obj, but got I
			//IL_094c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0951: Expected Obj, but got Unknown
			//IL_0c73: Expected Obj, but got I
			//IL_08b7: Expected I, but got Obj
			//IL_07f9: Expected Obj, but got I4
			//IL_0908: Expected I, but got Obj
			//IL_093e: Expected Obj, but got I4
			//IL_0dca: Unknown result type (might be due to invalid IL or missing references)
			//IL_0dcf: Expected Obj, but got Unknown
			//IL_0d35: Expected I, but got Obj
			//IL_0d86: Expected I, but got Obj
			//IL_0dbc: Expected Obj, but got I4
			Image[] array = approach;
			bool flag = approach == null;
			object obj = 0;
			object obj2 = 0;
			object obj4 = default;
			object obj3 = obj4;
			UnityEngine.Object obj5 = this;
			if (!flag)
			{
				object obj18 = default;
				Image image = default;
				object obj21 = default;
				Image image3 = default;
				object obj24 = default;
				Image image5 = default;
				object obj27 = default;
				Image image7 = default;
				object obj30 = default;
				Image image9 = default;
				object obj33 = default;
				object obj34 = default;
				while (true)
				{
					nint num;
					if ((nint)obj2 < array.Length)
					{
						if ((bool)array[obj])
						{
							bool flag2 = (object)array[obj] == null;
							obj3 = obj4;
							num = unchecked((nint)null);
							obj5 = array[obj];
							if (flag2)
							{
								break;
							}
							GameObject gameObject = array[obj].gameObject;
							bool flag3 = (object)gameObject == null;
							obj3 = obj4;
							num = unchecked((nint)null);
							obj5 = array[obj];
							if (flag3)
							{
								break;
							}
							gameObject.SetActive(value: false);
							obj4 = 0;
						}
						obj++;
						obj2 = obj;
						continue;
					}
					bool flag4 = prepBody;
					bool flag5 = !flag4;
					num = unchecked((nint)null);
					obj5 = prepBody;
					if (!flag5)
					{
						bool flag6 = (object)prepBody == null;
						obj3 = obj4;
						num = unchecked((nint)null);
						obj5 = prepBody;
						if (flag6)
						{
							break;
						}
						GameObject gameObject2 = prepBody.gameObject;
						bool flag7 = (object)gameObject2 == null;
						obj3 = obj4;
						num = unchecked((nint)null);
						obj5 = prepBody;
						if (flag7)
						{
							break;
						}
						gameObject2.SetActive(value: false);
						obj4 = 0;
						num = unchecked((nint)null);
						obj5 = gameObject2;
					}
					Image[] array2 = prepClothes;
					bool flag8 = prepClothes == null;
					obj3 = obj4;
					object obj6 = 0;
					nint num2 = num;
					object obj7 = 0;
					UnityEngine.Object obj8 = obj5;
					if (flag8)
					{
						break;
					}
					while (true)
					{
						if ((nint)obj7 < array2.Length)
						{
							bool flag9 = array2[obj6];
							bool flag10 = !flag9;
							num2 = unchecked((nint)null);
							obj8 = array2[obj6];
							if (!flag10)
							{
								bool flag11 = (object)array2[obj6] == null;
								obj3 = obj4;
								num = unchecked((nint)null);
								obj5 = array2[obj6];
								if (flag11)
								{
									break;
								}
								GameObject gameObject3 = array2[obj6].gameObject;
								bool flag12 = (object)gameObject3 == null;
								obj3 = obj4;
								num = unchecked((nint)null);
								obj5 = array2[obj6];
								if (flag12)
								{
									break;
								}
								gameObject3.SetActive(value: false);
								obj4 = 0;
								num2 = unchecked((nint)null);
								obj8 = gameObject3;
							}
							obj6++;
							obj7 = obj6;
							continue;
						}
						Image[] array3 = undressBody;
						bool flag13 = undressBody == null;
						object obj9 = 0;
						object obj10 = 0;
						obj3 = obj4;
						num = num2;
						obj5 = obj8;
						if (flag13)
						{
							break;
						}
						while (true)
						{
							if ((nint)obj10 < array3.Length)
							{
								bool flag14 = array3[obj9];
								bool flag15 = !flag14;
								num2 = unchecked((nint)null);
								obj8 = array3[obj9];
								if (!flag15)
								{
									bool flag16 = (object)array3[obj9] == null;
									obj3 = obj4;
									num = unchecked((nint)null);
									obj5 = array3[obj9];
									if (flag16)
									{
										break;
									}
									GameObject gameObject4 = array3[obj9].gameObject;
									bool flag17 = (object)gameObject4 == null;
									obj3 = obj4;
									num = unchecked((nint)null);
									obj5 = array3[obj9];
									if (flag17)
									{
										break;
									}
									gameObject4.SetActive(value: false);
									obj4 = 0;
									num2 = unchecked((nint)null);
									obj8 = gameObject4;
								}
								obj9++;
								obj10 = obj9;
								continue;
							}
							Image[] array4 = undressClothes;
							bool flag18 = undressClothes == null;
							obj3 = obj4;
							num = num2;
							obj5 = obj8;
							object obj11 = 0;
							object obj12 = 0;
							if (flag18)
							{
								break;
							}
							while (true)
							{
								if ((nint)obj12 < array4.Length)
								{
									bool flag19 = array4[obj11];
									bool flag20 = !flag19;
									num2 = unchecked((nint)null);
									obj8 = array4[obj11];
									if (!flag20)
									{
										bool flag21 = (object)array4[obj11] == null;
										obj3 = obj4;
										num = unchecked((nint)null);
										obj5 = array4[obj11];
										if (flag21)
										{
											break;
										}
										GameObject gameObject5 = array4[obj11].gameObject;
										bool flag22 = (object)gameObject5 == null;
										obj3 = obj4;
										num = unchecked((nint)null);
										obj5 = array4[obj11];
										if (flag22)
										{
											break;
										}
										gameObject5.SetActive(value: false);
										obj4 = 0;
										num2 = unchecked((nint)null);
										obj8 = gameObject5;
									}
									obj11++;
									obj12 = obj11;
									continue;
								}
								Image[] array5 = panties;
								bool flag23 = panties == null;
								object obj13 = 0;
								object obj14 = 0;
								obj3 = obj4;
								num = num2;
								obj5 = obj8;
								if (flag23)
								{
									break;
								}
								while (true)
								{
									if ((nint)obj14 < array5.Length)
									{
										if ((bool)array5[obj13])
										{
											bool flag24 = (object)array5[obj13] == null;
											obj3 = obj4;
											num = unchecked((nint)null);
											obj5 = array5[obj13];
											if (flag24)
											{
												break;
											}
											GameObject gameObject6 = array5[obj13].gameObject;
											bool flag25 = (object)gameObject6 == null;
											obj3 = obj4;
											num = unchecked((nint)null);
											obj5 = array5[obj13];
											if (flag25)
											{
												break;
											}
											gameObject6.SetActive(value: false);
											obj4 = 0;
										}
										obj13++;
										obj14 = obj13;
										continue;
									}
									if (undressUnderwear != null)
									{
										Image[] array6 = undressUnderwear;
										object obj15 = 0;
										object obj16 = 0;
										while ((nint)obj16 < array6.Length)
										{
											if ((bool)array6[obj15])
											{
												bool flag26 = (object)array6[obj15] == null;
												obj3 = obj4;
												num = unchecked((nint)null);
												obj5 = array6[obj15];
												if (flag26)
												{
													goto end_IL_06f3;
												}
												GameObject gameObject7 = array6[obj15].gameObject;
												bool flag27 = (object)gameObject7 == null;
												obj3 = obj4;
												num = unchecked((nint)null);
												obj5 = array6[obj15];
												if (flag27)
												{
													goto end_IL_06f3;
												}
												gameObject7.SetActive(value: false);
												obj4 = 0;
											}
											obj15++;
											obj16 = obj15;
										}
									}
									Image[] array7 = new Image[6];
									bool flag28 = array7 == null;
									obj3 = obj4;
									num = 6;
									obj5 = (UnityEngine.Object)(object)typeof(Image[]);
									if (flag28)
									{
										break;
									}
									if ((object)nakedStand != null)
									{
										object obj17 = array7;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1453 @ rdx_v52+40]");
										num = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										bool flag29 = obj18 == null;
										obj3 = obj4;
										obj5 = nakedStand;
										if (flag29)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											throw image;
										}
									}
									array7[0] = nakedStand;
									if ((object)nakedLook1 != null)
									{
										object obj19 = array7;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1523 @ rdx_v50+40]");
										object obj20 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										bool flag30 = obj21 == null;
										obj3 = obj4;
										Image image2 = nakedLook1;
										if (flag30)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											throw image3;
										}
									}
									array7[1] = nakedLook1;
									if ((object)nakedLook2 != null)
									{
										object obj22 = array7;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1564 @ rdx_v48+40]");
										object obj23 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										bool flag31 = obj24 == null;
										obj3 = obj4;
										Image image4 = nakedLook2;
										if (flag31)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											throw image5;
										}
									}
									array7[2] = nakedLook2;
									if ((object)dressing != null)
									{
										object obj25 = array7;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1590 @ rdx_v46+40]");
										object obj26 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										bool flag32 = obj27 == null;
										obj3 = obj4;
										Image image6 = dressing;
										if (flag32)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											throw image7;
										}
									}
									array7[3] = dressing;
									if ((object)closeLocker != null)
									{
										object obj28 = array7;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1616 @ rdx_v44+40]");
										object obj29 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										bool flag33 = obj30 == null;
										obj3 = obj4;
										Image image8 = closeLocker;
										if (flag33)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											throw image9;
										}
									}
									array7[4] = closeLocker;
									if ((object)sit != null)
									{
										object obj31 = array7;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1642 @ rdx_v42+40]");
										object obj32 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										bool flag34 = obj33 == null;
										obj3 = obj4;
										Image image10 = sit;
										if (flag34)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											throw obj34;
										}
									}
									array7[5] = sit;
									object obj35 = 0;
									object obj36 = 0;
									while (true)
									{
										if ((nint)obj36 < array7.Length)
										{
											if ((bool)array7[obj35])
											{
												bool flag35 = (object)array7[obj35] == null;
												obj3 = obj4;
												num = unchecked((nint)null);
												obj5 = array7[obj35];
												if (flag35)
												{
													break;
												}
												GameObject gameObject8 = array7[obj35].gameObject;
												bool flag36 = (object)gameObject8 == null;
												obj3 = obj4;
												num = unchecked((nint)null);
												obj5 = array7[obj35];
												if (flag36)
												{
													break;
												}
												gameObject8.SetActive(value: false);
												obj4 = 0;
											}
											obj35++;
											obj36 = obj35;
											continue;
										}
										_sitPose = 0;
										_blinkShut = false;
										ApplySitFace();
										return;
									}
									break;
									continue;
									end_IL_06f3:
									break;
								}
								break;
							}
							break;
						}
						break;
					}
					break;
				}
			}
			throw new NullReferenceException();
		}

		private void ShowOnly(Image frame)
		{
			//IL_0377: Expected Obj, but got I4
			//IL_0385: Expected I, but got Obj
			//IL_003c: Expected Obj, but got I
			//IL_005f: Expected I, but got Obj
			//IL_00b8: Expected Obj, but got I
			//IL_01fe: Expected Obj, but got I4
			//IL_0207: Expected Obj, but got I4
			//IL_0134: Expected Obj, but got I
			//IL_01b0: Expected Obj, but got I
			//IL_0316: Unknown result type (might be due to invalid IL or missing references)
			//IL_031b: Expected Obj, but got Unknown
			//IL_0281: Expected I, but got Obj
			//IL_028a: Expected Obj, but got I4
			//IL_029b: Expected I, but got Obj
			//IL_02d3: Expected I, but got Obj
			//IL_02dc: Expected Obj, but got I4
			//IL_02ed: Expected I, but got Obj
			Image[] array = new Image[4];
			bool flag = array == null;
			object obj = 4;
			nint num = (nint)typeof(Image[]);
			if (!flag)
			{
				if ((object)nakedStand != null)
				{
					object obj2 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v117 @ rdx_v33+40]");
					obj = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag2 = obj3 == null;
					num = (nint)nakedStand;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Image image = default;
						throw image;
					}
				}
				array[0] = nakedStand;
				if ((object)nakedLook1 != null)
				{
					object obj4 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v290 @ rdx_v31+40]");
					object obj5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj6 = default;
					bool flag3 = obj6 == null;
					Image image2 = nakedLook1;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Image image3 = default;
						throw image3;
					}
				}
				array[1] = nakedLook1;
				if ((object)nakedLook2 != null)
				{
					object obj7 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v392 @ rdx_v29+40]");
					object obj8 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj9 = default;
					bool flag4 = obj9 == null;
					Image image4 = nakedLook2;
					if (flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Image image5 = default;
						throw image5;
					}
				}
				array[2] = nakedLook2;
				if ((object)sit != null)
				{
					object obj10 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v453 @ rdx_v27+40]");
					object obj11 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj12 = default;
					bool flag5 = obj12 == null;
					Image image6 = sit;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj13 = default;
						throw obj13;
					}
				}
				array[3] = sit;
				object obj14 = 0;
				object obj15 = 0;
				while (true)
				{
					if ((nint)obj15 < array.Length)
					{
						bool active = array[obj14] == frame;
						if ((bool)array[obj14])
						{
							bool flag6 = (object)array[obj14] == null;
							nint num2 = unchecked((nint)null);
							obj = 0;
							num = (nint)array[obj14];
							if (flag6)
							{
								break;
							}
							GameObject gameObject = array[obj14].gameObject;
							bool flag7 = (object)gameObject == null;
							num2 = unchecked((nint)null);
							obj = 0;
							num = (nint)array[obj14];
							if (flag7)
							{
								break;
							}
							gameObject.SetActive(active);
						}
						obj14++;
						obj15 = obj14;
						continue;
					}
					_sitPose = 0;
					_blinkShut = false;
					ApplySitFace();
					return;
				}
			}
			throw new NullReferenceException();
		}

		private void SetHole(int step)
		{
			//IL_00b6: Expected Obj, but got I4
			//IL_0126: Expected Obj, but got I4
			if ((bool)hole0)
			{
				GameObject gameObject = hole0.gameObject;
				bool active = step == 0;
				gameObject.SetActive(active);
			}
			if ((bool)hole50)
			{
				GameObject gameObject2 = hole50.gameObject;
				object obj = step - 1;
				bool active2 = obj == null;
				gameObject2.SetActive(active2);
			}
			if ((bool)hole70)
			{
				GameObject gameObject3 = hole70.gameObject;
				object obj2 = step - 2;
				bool active3 = obj2 == null;
				gameObject3.SetActive(active3);
			}
		}

		private unsafe void SetKnob(float degrees)
		{
			//IL_0036: Expected VT, but got Ref
			//IL_004e: Expected VT, but got Ref
			if ((bool)knob)
			{
				object obj = default;
				Quaternion quaternion = Quaternion.Euler((Vector3)(&obj));
				knob.localRotation = (Quaternion)(&obj);
			}
		}

		private void SetUIVisible(bool on)
		{
			if ((bool)uiRoot)
			{
				uiRoot.SetActive(on);
			}
		}

		private unsafe void UpdateSizeUI()
		{
			//IL_0417: Expected I4, but got Obj
			//IL_02ad: Expected VT, but got Ref
			//IL_03f0: Expected VT, but got Ref
			//IL_02e9: Expected VT, but got Ref
			if ((bool)peekButton)
			{
				bool interactable;
				if (_state != State.Select)
				{
					interactable = false;
				}
				else
				{
					int num = ~_selected;
					interactable = (byte)(num >> 31) != 0;
				}
				peekButton.interactable = interactable;
				Text componentInChildren = peekButton.GetComponentInChildren<Text>(includeInactive: true);
				if ((bool)componentInChildren)
				{
					bool flag = _selected != 0;
					string key = "room.button.peek";
					if (!flag)
					{
						key = "room.button.wait";
					}
					string text = LockerTexts.Get(key);
					componentInChildren.text = text;
				}
			}
			bool flag3;
			if ((bool)sizeCursor)
			{
				if (_selected >= 0)
				{
					Button[] array = sizeButtons;
					if (_selected < array.Length)
					{
						Button[] array2 = sizeButtons;
						int selected = _selected;
						bool flag2 = array2[selected];
						flag3 = flag2;
						goto IL_01e1;
					}
				}
				flag3 = false;
				goto IL_01e1;
			}
			goto IL_02f7;
			IL_01e1:
			GameObject gameObject = sizeCursor.gameObject;
			gameObject.SetActive(flag3);
			float num2 = default;
			if (flag3)
			{
				Button[] array3 = sizeButtons;
				int selected2 = _selected;
				Transform transform = array3[selected2].transform;
				bool flag4 = (object)transform.GetType() != typeof(RectTransform);
				Transform transform2 = null;
				if (!flag4)
				{
					transform2 = transform;
				}
				if ((object)transform2 == null)
				{
					Text componentInChildren2 = transform.GetComponentInChildren<Text>((byte)(int)typeof(RectTransform) != 0);
					throw new NullReferenceException();
				}
				Rect rect = ((RectTransform)transform2).rect;
				Vector3 vector = transform2.TransformPoint((Vector3)(&num2));
				Vector3 position = sizeCursor.position;
				Vector3 position2 = sizeCursor.position;
				sizeCursor.position = (Vector3)(&num2);
				float num3 = default;
				num2 = num3;
			}
			goto IL_02f7;
			IL_02f7:
			Button[] array4 = sizeButtons;
			bool flag5 = false;
			bool flag6 = false;
			while ((flag6 ? 1 : 0) < array4.Length)
			{
				Button[] array5 = sizeButtons;
				if ((bool)array5[flag5 ? 1u : 0u])
				{
					Button[] array6 = sizeButtons;
					Text componentInChildren3 = array6[flag5 ? 1u : 0u].GetComponentInChildren<Text>();
					if ((bool)componentInChildren3)
					{
						if ((flag5 ? 1 : 0) == _selected)
						{
						}
						componentInChildren3.color = (Color)(&num2);
					}
				}
				array4 = sizeButtons;
				flag5 = (byte)((flag5 ? 1u : 0u) + 1u) != 0;
				flag6 = flag5;
			}
		}

		private void ClearLog()
		{
			//IL_00d8: Expected Obj, but got I4
			//IL_00e1: Expected Obj, but got I4
			//IL_00ef: Unknown result type (might be due to invalid IL or missing references)
			//IL_00f4: Expected Obj, but got Unknown
			//IL_0073: Expected I, but got Obj
			Text[] array = logLines;
			object obj = 0;
			object obj2 = 0;
			while ((nint)obj2 < array.Length)
			{
				UnityEngine.Object obj3 = array[obj];
				if ((bool)array[obj])
				{
					nint num = (nint)obj3;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v261 @ r8_v7 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
				}
				obj++;
				obj2 = obj;
			}
			if ((bool)logRoot)
			{
				logRoot.SetActive(value: false);
			}
		}

		private void AddLog(string line)
		{
			//IL_0056: Expected Obj, but got I4
			//IL_005f: Expected Obj, but got I4
			//IL_0245: Expected Obj, but got I4
			//IL_0193: Expected Obj, but got I4
			//IL_0221: Unknown result type (might be due to invalid IL or missing references)
			//IL_0226: Expected Obj, but got Unknown
			//IL_01e6: Expected I, but got Obj
			//IL_00b0: Unknown result type (might be due to invalid IL or missing references)
			//IL_00b5: Expected Obj, but got Unknown
			//IL_0117: Unknown result type (might be due to invalid IL or missing references)
			//IL_011c: Expected Obj, but got Unknown
			//IL_0144: Expected I, but got Obj
			if ((bool)logRoot)
			{
				logRoot.SetActive(value: true);
			}
			Text[] array = logLines;
			object obj = 0;
			object obj2 = 0;
			Text[] array2;
			while (true)
			{
				array2 = logLines;
				object obj3 = array.Length - 1;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
				{
					break;
				}
				if ((bool)array2[obj])
				{
					Text[] array3 = logLines;
					object obj4 = obj + 1;
					if ((bool)array3[obj4])
					{
						Text[] array4 = logLines;
						Text text = array4[obj];
						object obj5 = obj + 1;
						string text2 = array4[obj5].text;
						nint num = (nint)text;
						text.text = text2;
					}
				}
				array = logLines;
				obj++;
				obj2 = obj;
			}
			UnityEngine.Object obj7;
			if (array2.Length != 0)
			{
				object obj6 = array2.Length - 1;
				obj7 = array2[obj6];
			}
			else
			{
				obj7 = null;
			}
			if ((bool)obj7)
			{
				nint num2 = (nint)obj7;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v506 @ r8_v6 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
				_003CFadeInText_003Ed__190 obj8 = new _003CFadeInText_003Ed__190(0);
				obj8._003C_003E1__state = 0;
				obj8.t = (Text)obj7;
				Coroutine coroutine = StartCoroutine(obj8);
			}
		}

		[IteratorStateMachine(typeof(_003CFadeInText_003Ed__190))]
		private IEnumerator FadeInText(Text t)
		{
			_003CFadeInText_003Ed__190 obj = new _003CFadeInText_003Ed__190(0);
			obj._003C_003E1__state = 0;
			obj.t = t;
			return obj;
		}

		private float PeekSeconds(RoomPhase p)
		{
			if (peekSecondsByPhase != null)
			{
				float[] array = peekSecondsByPhase;
				if ((int)p < array.Length)
				{
					return array[(int)p];
				}
			}
			return 5f;
		}

		private static string PhaseName(RoomPhase p)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C19]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = default;
			string text = num.ToString();
			string key = "locker.stage" + text;
			return LockerTexts.Get(key);
		}

		private static string SituationKey(RoomPhase p)
		{
			//IL_0041: Expected Obj, but got I4
			//IL_0058: Unknown result type (might be due to invalid IL or missing references)
			//IL_005d: Expected Obj, but got Unknown
			//IL_0074: Unknown result type (might be due to invalid IL or missing references)
			//IL_0079: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6C1A]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			bool flag = p == RoomPhase.Approach;
			if (!flag)
			{
				object obj = p - 1;
				if (!flag)
				{
					object obj2 = obj - 1;
					if (!flag)
					{
						object obj3 = obj2 - 1;
						if (!flag)
						{
							if ((nint)obj3 != 1)
							{
								return "room.log.close";
							}
							return "room.log.dressing";
						}
						return "room.log.naked";
					}
					return "room.log.undress";
				}
				return "room.log.prep";
			}
			return "room.log.approach";
		}

		private void SetupAudio()
		{
			GameObject gameObject = base.gameObject;
			AudioSource sfx = gameObject.AddComponent<AudioSource>();
			_sfx = sfx;
			_sfx.playOnAwake = false;
			float volume = PlayerPrefs.GetFloat("SE", 0.5f);
			_sfx.volume = volume;
			GameObject gameObject2 = base.gameObject;
			AudioSource music = gameObject2.AddComponent<AudioSource>();
			_music = music;
			_music.playOnAwake = false;
			_music.loop = true;
			float num = PlayerPrefs.GetFloat("BGM", 0.5f);
			float volume2 = num * bgmVolumeScale;
			_music.volume = volume2;
			if ((bool)bgm)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B31120");
				_music.Play();
			}
		}

		private void Play(AudioClip clip)
		{
			if ((bool)clip && (bool)_sfx)
			{
				_sfx.PlayOneShot(clip);
			}
		}

		[IteratorStateMachine(typeof(_003CFadeTo_003Ed__196))]
		private IEnumerator FadeTo(float target, float time)
		{
			_003CFadeTo_003Ed__196 obj = new _003CFadeTo_003Ed__196(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.target = target;
			obj.time = time;
			return obj;
		}

		private unsafe void SetFade(float a)
		{
			//IL_0050: Expected VT, but got Ref
			if ((bool)fade)
			{
				Color color = fade.color;
				object obj = default;
				fade.color = (Color)(&obj);
				bool flag = a < 0.01f;
				float num = a - 0.01f;
				bool flag2 = num == 0f;
				bool flag3 = !flag;
				bool flag4 = !flag2;
				bool raycastTarget = flag4 & flag3;
				fade.raycastTarget = raycastTarget;
			}
		}

		[IteratorStateMachine(typeof(_003CPunch_003Ed__198))]
		private IEnumerator Punch(Transform tr)
		{
			_003CPunch_003Ed__198 obj = new _003CPunch_003Ed__198(0);
			obj._003C_003E1__state = 0;
			obj.tr = tr;
			return obj;
		}

		private static Image Pick(Image[] list, int i)
		{
			if (list != null && i >= 0 && i < list.Length)
			{
				if (i < list.Length)
				{
					return list[i];
				}
				return (Image)(object)new IndexOutOfRangeException();
			}
			return null;
		}

		private static void SetActive(Image img, bool on)
		{
			if ((bool)img)
			{
				GameObject gameObject = img.gameObject;
				gameObject.SetActive(on);
			}
		}

		private static float EaseOut(float t)
		{
			//IL_0084: Expected F4, but got I4
			float num;
			if (!(0f > t))
			{
				bool flag = !(t > 1f);
				num = t;
				if (!flag)
				{
					float num2 = 1f - 1f;
					float num3 = num2 * num2;
					return 1f - num3;
				}
			}
			else
			{
				num = 0f;
			}
			float num4 = 1f - num;
			float num5 = num4 * num4;
			return 1f - num5;
		}

		public ChangingRoomManager()
		{
			//IL_0010: Expected VT, but got I4
			//IL_004b: Expected I4, but got I8
			//IL_00e5: Expected VT, but got I4
			//IL_0101: Expected VT, but got I4
			//IL_0303: Expected I4, but got I8
			//IL_033a: Expected I4, but got I8
			//IL_0396: Expected I4, but got I8
			_ = 1084227584;
			blinkTime = 0.12f;
			delta70 = (Vector2Int)40;
			returnScene = "Scenes/Lobby";
			exitFadeTime = 0.6f;
			testMonth = 6;
			testSitSM = true;
			bgmVolumeScale = 1f;
			people = new Image[3];
			approach = new Image[4];
			prepClothes = new Image[4];
			undressBody = new Image[4];
			undressClothes = new Image[16];
			panties = new Image[3];
			undressUnderwear = new Image[4];
			sit1 = new SitPose();
			sit2 = new SitPose();
			sizeButtons = new Button[4];
			dexIcons = new Image[10];
			dexUnknown = new GameObject[10];
			pantyIcons = new Sprite[10];
			extendButtonHeight = 104f;
			logLines = new Text[3];
			_turns = new List<Turn>();
			_turnIndex = -1;
			_state = State.Busy;
			_deltas = new int[4];
			_selected = -1;
			_sitEye = 1;
			_sitMouth = 1;
			EditorTimeline = new List<string>();
			_sessionFound = new List<int>();
			_pendingDexPunch = -1;
		}
	}
}

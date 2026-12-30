using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using DG.Tweening;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public class PlayerActionSequencer : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CBottomChangeCoroutine_003Ed__11 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public Action onOutfitChange;

			public Action onFinish;

			public DanaPose pose;

			public bool isUndressing;

			private PlayerController _003Cplayer_003E5__2;

			private string _003CsecondArm_003E5__3;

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
			public _003CBottomChangeCoroutine_003Ed__11(int _003C_003E1__state)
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
				//IL_02b3: Expected I4, but got I8
				//IL_0653: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_0254: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_01c9: Expected I4, but got I8
				//IL_0048: Unknown result type (might be due to invalid IL or missing references)
				//IL_004d: Expected Obj, but got Unknown
				//IL_012f: Expected I4, but got I8
				//IL_0337: Expected Obj, but got I8
				//IL_0351: Expected Obj, but got I8
				//IL_008a: Expected I4, but got I8
				PlayerActionSequencer playerActionSequencer = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (flag)
					{
						Action action = onOutfitChange;
						_003C_003E1__state = -1;
						if (onOutfitChange != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v63.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
						}
						goto IL_06f7;
					}
					object obj2 = obj - 1;
					if (!flag)
					{
						object obj3 = obj2 - 1;
						if (!flag)
						{
							if ((nint)obj3 != 1)
							{
								goto IL_067c;
							}
							_003C_003E1__state = -1;
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetBodyIndex(4);
								if ((object)_003Cplayer_003E5__2 != null)
								{
									_003Cplayer_003E5__2.SetArm("Arm1");
									Action action2 = onFinish;
									if (onFinish != null)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v614.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
									}
									_003CsecondArm_003E5__3 = null;
									goto IL_0696;
								}
							}
						}
						else
						{
							_003C_003E1__state = -1;
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm(_003CsecondArm_003E5__3);
								Action action3 = onOutfitChange;
								if (onOutfitChange != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v557.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
								WaitForSeconds waitForSeconds = new WaitForSeconds(1.5f);
								_003C_003E2__current = waitForSeconds;
								_003C_003E1__state = 4;
								return true;
							}
						}
					}
					else
					{
						Action action4 = onOutfitChange;
						_003C_003E1__state = -1;
						if (onOutfitChange != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v303.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
						}
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetBodyIndex(4);
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm("Arm1");
								goto IL_06f7;
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						playerActionSequencer.IsBusy = true;
						PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
						_003Cplayer_003E5__2 = playerController;
						if (_003Cplayer_003E5__2 == null)
						{
							playerActionSequencer.IsBusy = false;
							Action action5 = onOutfitChange;
							if (onOutfitChange != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v589.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							}
							Action action6 = onFinish;
							if (onFinish != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v469.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							}
							goto IL_067c;
						}
						DanaPose danaPose = pose;
						ReceptionSfxManager receptionSfxManager = default;
						if (pose <= DanaPose.C1)
						{
							object obj4 = 6442450944L;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v416 @ rdx_v30+488CE0+v411 @ rbx_v5 (Reception.Data.DanaPose)*4]");
							object obj5 = 0 + 6442450944L;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v425 @ rcx_v43 (should have been resolved before IL gen)");
						}
						else
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BA3960");
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E2F0");
							if (0 < 0)
							{
								receptionSfxManager?.PlayClothesOnOff();
								if ((object)_003Cplayer_003E5__2 != null)
								{
									_003Cplayer_003E5__2.SetPose("Player_squat");
									if ((object)_003Cplayer_003E5__2 != null)
									{
										_003Cplayer_003E5__2.SetBodyIndex(4);
										if ((object)_003Cplayer_003E5__2 != null)
										{
											_003Cplayer_003E5__2.SetArm("Arm1");
											WaitForSeconds waitForSeconds2 = new WaitForSeconds(1.5f);
											_003C_003E2__current = waitForSeconds2;
											_003C_003E1__state = 1;
											return true;
										}
									}
								}
								goto IL_0644;
							}
						}
						receptionSfxManager?.PlayClothesOnOff();
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetPose("Player_squat");
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetBodyIndex(0);
								string text = default;
								bool flag2 = string.IsNullOrEmpty(text);
								if (flag2)
								{
									if (!string.IsNullOrEmpty(null))
									{
										if ((object)_003Cplayer_003E5__2 == null)
										{
											goto IL_0644;
										}
										_003Cplayer_003E5__2.SetArm(null);
									}
									WaitForSeconds waitForSeconds3 = new WaitForSeconds(1.5f);
									_003C_003E2__current = waitForSeconds3;
									_003C_003E1__state = 2;
									return true;
								}
								bool flag3 = isUndressing != flag2;
								string text2 = null;
								if (!flag3)
								{
									text2 = text;
								}
								_003CsecondArm_003E5__3 = text2;
								if ((object)_003Cplayer_003E5__2 != null)
								{
									string arm = text;
									if (!isUndressing)
									{
										arm = null;
									}
									_003Cplayer_003E5__2.SetArm(arm);
									WaitForSeconds waitForSeconds4 = new WaitForSeconds(1.5f);
									_003C_003E2__current = waitForSeconds4;
									_003C_003E1__state = 3;
									return true;
								}
							}
						}
					}
				}
				goto IL_0644;
				IL_067c:
				return false;
				IL_0696:
				if ((object)_003C_003E4__this == null)
				{
					goto IL_0644;
				}
				playerActionSequencer.IsBusy = false;
				goto IL_067c;
				IL_0644:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_06f7:
				Action action7 = onFinish;
				if (onFinish != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v335.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
				goto IL_0696;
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
		private sealed class _003CDickBackCoroutine_003Ed__25 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerController player;

			public TouchPoseInfo info;

			public DanaPose dana;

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
			public _003CDickBackCoroutine_003Ed__25(int _003C_003E1__state)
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
				//IL_0138: Expected I4, but got I8
				//IL_0143: Expected Obj, but got I4
				//IL_02c3: Expected I4, but got Obj
				//IL_0275: Expected Obj, but got I8
				//IL_028f: Expected Obj, but got I8
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)player != null)
					{
						player.SetPose("Player_stand");
						if ((object)player != null)
						{
							player.SetBodyIndex(4);
							TouchPoseInfo touchPoseInfo = info;
							if (info != null && (object)player != null)
							{
								player.SetArm(touchPoseInfo.armName);
								_003Ci_003E5__2 = 0;
								goto IL_02e5;
							}
						}
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_02ae;
					}
					int num = _003Ci_003E5__2 & 1;
					bool flag = num == 0;
					TouchPoseInfo touchPoseInfo2 = info;
					_003C_003E1__state = -1;
					object obj = !flag;
					string arm;
					if (obj == null)
					{
						if (info == null)
						{
							goto IL_02b4;
						}
						arm = touchPoseInfo2.armNameAlt;
					}
					else
					{
						if (info == null)
						{
							goto IL_02b4;
						}
						arm = touchPoseInfo2.armName;
					}
					if ((object)player != null)
					{
						player.SetArm(arm);
						int num2 = _003Ci_003E5__2 + 1;
						_003Ci_003E5__2 = num2;
						goto IL_02e5;
					}
				}
				goto IL_02b4;
				IL_02ae:
				return false;
				IL_02e5:
				if (_003Ci_003E5__2 < 8)
				{
					WaitForSeconds waitForSeconds = new WaitForSeconds(0.5f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
				if ((object)player != null)
				{
					player.SetArm("Arm1");
					DanaPose danaPose = dana;
					if (dana <= DanaPose.C1)
					{
						object obj2 = 6442450944L;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v223 @ r8_v4+489334+v83 @ rax_v5 (Reception.Data.DanaPose)*4]");
						object obj3 = 0 + 6442450944L;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v230 @ rcx_v6 (should have been resolved before IL gen)");
					}
					else if ((object)player == null)
					{
						goto IL_02b4;
					}
					player.SetStandB4OffsetPixels(300f);
					goto IL_02ae;
				}
				goto IL_02b4;
				IL_02b4:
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
		private sealed class _003CInstantCoroutine_003Ed__15 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public Action onComplete;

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
			public _003CInstantCoroutine_003Ed__15(int _003C_003E1__state)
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
				//IL_00a1: Expected I4, but got I8
				//IL_0114: Expected I4, but got Obj
				PlayerActionSequencer playerActionSequencer = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						playerActionSequencer.IsBusy = true;
						WaitForSeconds waitForSeconds = new WaitForSeconds(0.3f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_0106;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0106;
					}
					playerActionSequencer.IsBusy = false;
					Action action = onComplete;
					if (onComplete != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v93.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
				}
				return false;
				IL_0106:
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
		private sealed class _003COrderRefusedCoroutine_003Ed__21 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public Action onApplyEffect;

			public DanaPose currentPose;

			private PlayerController _003Cplayer_003E5__2;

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
			public _003COrderRefusedCoroutine_003Ed__21(int _003C_003E1__state)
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
				//IL_01a7: Expected I4, but got I8
				//IL_02f9: Expected I4, but got Obj
				//IL_026a: Expected Obj, but got I8
				//IL_0284: Expected Obj, but got I8
				PlayerActionSequencer playerActionSequencer = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						playerActionSequencer.IsBusy = true;
						PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
						_003Cplayer_003E5__2 = playerController;
						if (!(_003Cplayer_003E5__2 != null))
						{
							playerActionSequencer.IsBusy = false;
							Action action = onApplyEffect;
							if (onApplyEffect != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v207.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							}
							goto IL_0343;
						}
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayOrderMurmurWithRefuse();
						}
						string commandArmForPose = GetCommandArmForPose(currentPose);
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetPose("Player_lean_1");
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm(commandArmForPose);
								WaitForSeconds waitForSeconds = new WaitForSeconds(2.5f);
								_003C_003E2__current = waitForSeconds;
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
						goto IL_0343;
					}
					_003C_003E1__state = -1;
					if ((object)_003Cplayer_003E5__2 != null)
					{
						_003Cplayer_003E5__2.SetPose("Player_stand");
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetBodyIndex(4);
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm("Arm1");
								DanaPose danaPose = currentPose;
								if (currentPose <= DanaPose.C1)
								{
									object obj = 6442450944L;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v248 @ rdx_v8+4899F0+v104 @ rax_v10 (Reception.Data.DanaPose)*4]");
									object obj2 = 0 + 6442450944L;
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v254 @ rcx_v12 (should have been resolved before IL gen)");
								}
								else if ((object)_003Cplayer_003E5__2 == null)
								{
									goto IL_02ea;
								}
								_003Cplayer_003E5__2.SetStandB4OffsetPixels(300f);
								Action action2 = onApplyEffect;
								if (onApplyEffect != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v330.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
								if ((object)_003C_003E4__this != null)
								{
									playerActionSequencer.IsBusy = false;
									return false;
								}
							}
						}
					}
				}
				goto IL_02ea;
				IL_02ea:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0343:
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
		private sealed class _003COrderSequenceCoroutine_003Ed__19 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public Action onApplyEffect;

			public DanaPose currentPose;

			public DanaPose targetPose;

			private PlayerController _003Cplayer_003E5__2;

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
			public _003COrderSequenceCoroutine_003Ed__19(int _003C_003E1__state)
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
				//IL_01e6: Expected I4, but got I8
				//IL_0358: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_00ac: Expected I4, but got I8
				//IL_005c: Expected I4, but got I8
				//IL_016f: Expected Obj, but got I8
				//IL_0189: Expected Obj, but got I8
				PlayerActionSequencer playerActionSequencer = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj == 1)
						{
							Action action = onApplyEffect;
							_003C_003E1__state = -1;
							if (onApplyEffect != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v199.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							}
							if ((object)_003C_003E4__this == null)
							{
								goto IL_0349;
							}
							playerActionSequencer.IsBusy = false;
						}
						goto IL_0381;
					}
					_003C_003E1__state = -1;
					if ((object)_003Cplayer_003E5__2 != null)
					{
						_003Cplayer_003E5__2.SetPose("Player_stand");
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetBodyIndex(4);
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm("Arm1");
								DanaPose danaPose = targetPose;
								if (targetPose <= DanaPose.C1)
								{
									object obj2 = 6442450944L;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v263 @ rdx_v16+489D3C+v115 @ rax_v29 (Reception.Data.DanaPose)*4]");
									object obj3 = 0 + 6442450944L;
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v272 @ rcx_v30 (should have been resolved before IL gen)");
								}
								else if ((object)_003Cplayer_003E5__2 == null)
								{
									goto IL_0349;
								}
								_003Cplayer_003E5__2.SetStandB4OffsetPixels(300f);
								WaitForSeconds waitForSeconds = new WaitForSeconds(1.5f);
								_003C_003E2__current = waitForSeconds;
								_003C_003E1__state = 2;
								return true;
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						playerActionSequencer.IsBusy = true;
						PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
						_003Cplayer_003E5__2 = playerController;
						if (!(_003Cplayer_003E5__2 != null))
						{
							playerActionSequencer.IsBusy = false;
							Action action2 = onApplyEffect;
							if (onApplyEffect != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v216.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								return false;
							}
							goto IL_0381;
						}
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayOrderMurmurWithReaction();
						}
						string commandArmForPose = GetCommandArmForPose(currentPose);
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetPose("Player_lean_1");
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm(commandArmForPose);
								WaitForSeconds waitForSeconds2 = new WaitForSeconds(4f);
								_003C_003E2__current = waitForSeconds2;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
				}
				goto IL_0349;
				IL_0349:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0381:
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
		private sealed class _003CPlayerMasturbateCoroutine_003Ed__34 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public Action onSequenceDone;

			private PlayerController _003Cplayer_003E5__2;

			private int _003CtoggleCount_003E5__3;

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
			public _003CPlayerMasturbateCoroutine_003Ed__34(int _003C_003E1__state)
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
				//IL_01e9: Expected I4, but got I8
				//IL_01f4: Expected Obj, but got I4
				//IL_02f9: Expected I4, but got Obj
				//IL_0193: Expected Obj, but got I4
				//IL_02ae: Expected Obj, but got I4
				PlayerActionSequencer playerActionSequencer = _003C_003E4__this;
				DanaPose danaPose;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						playerActionSequencer.IsBusy = true;
						PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
						_003Cplayer_003E5__2 = playerController;
						if (!(_003Cplayer_003E5__2 != null))
						{
							playerActionSequencer.IsBusy = false;
							object obj = 0;
							goto IL_02b3;
						}
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayPlayerMasturbation();
						}
						GameStateManager gameStateManager = GameStateManager.Instance;
						if ((object)GameStateManager.Instance != null)
						{
							GameState gameState = gameStateManager.State;
							if (gameStateManager.State != null)
							{
								danaPose = gameState.currentDanaPose;
								goto IL_036a;
							}
						}
						danaPose = DanaPose.A;
						goto IL_036a;
					}
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_03ac;
					}
					int num = _003Ci_003E5__4 & _003C_003E1__state;
					bool flag = num == 0;
					_003C_003E1__state = -1;
					object obj2 = !flag;
					string arm = "Arm8-1";
					if (obj2 == null)
					{
						arm = "Arm8-2";
					}
					if ((object)_003Cplayer_003E5__2 != null)
					{
						_003Cplayer_003E5__2.SetArm(arm);
						int num2 = _003Ci_003E5__4 + 1;
						_003Ci_003E5__4 = num2;
						goto IL_0389;
					}
				}
				goto IL_02eb;
				IL_036a:
				if ((object)_003Cplayer_003E5__2 != null)
				{
					_003Cplayer_003E5__2.SetPose("Player_stand");
					if ((object)_003Cplayer_003E5__2 != null)
					{
						_003Cplayer_003E5__2.SetBodyIndex(0);
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetArm("Arm8-1");
							_003C_003E4__this.ApplyMasturbateOffset(_003Cplayer_003E5__2, danaPose);
							_003CtoggleCount_003E5__3 = 10;
							goto IL_0389;
						}
					}
				}
				goto IL_02eb;
				IL_02b3:
				Action action = onSequenceDone;
				if (onSequenceDone != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v198.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
				goto IL_03ac;
				IL_03ac:
				return false;
				IL_02eb:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0389:
				if (_003Ci_003E5__4 < _003CtoggleCount_003E5__3)
				{
					WaitForSeconds waitForSeconds = new WaitForSeconds(0.5f);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
				if ((object)_003Cplayer_003E5__2 != null)
				{
					_003Cplayer_003E5__2.SetArm("Arm8-1");
					object obj = 0;
					goto IL_02b3;
				}
				goto IL_02eb;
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
		private sealed class _003CPlayerMasturbateCumshotCoroutine_003Ed__40 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public Action onDone;

			private PlayerController _003Cplayer_003E5__2;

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
			public _003CPlayerMasturbateCumshotCoroutine_003Ed__40(int _003C_003E1__state)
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
				//IL_00d8: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0066: Expected I4, but got I8
				//IL_01cb: Expected I4, but got Obj
				//IL_0052: Expected I4, but got I8
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj == 1)
						{
							_003C_003E1__state = -1;
							goto IL_0113;
						}
						goto IL_01ea;
					}
					_003C_003E1__state = -1;
					if ((object)_003Cplayer_003E5__2 != null)
					{
						_003Cplayer_003E5__2.SetArm("Arm8-1");
						WaitForSeconds waitForSeconds = new WaitForSeconds(0.5f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						return true;
					}
				}
				else
				{
					_003C_003E1__state = -1;
					PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
					_003Cplayer_003E5__2 = playerController;
					if (!(_003Cplayer_003E5__2 != null))
					{
						goto IL_0113;
					}
					if ((object)_003Cplayer_003E5__2 != null)
					{
						_003Cplayer_003E5__2.SetArm("Arm8-3");
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayCumshot();
						}
						WaitForSeconds waitForSeconds2 = new WaitForSeconds(3f);
						_003C_003E2__current = waitForSeconds2;
						_003C_003E1__state = 1;
						return true;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0113:
				Action action = onDone;
				if (onDone != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v97.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
				goto IL_01ea;
				IL_01ea:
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
		private sealed class _003CPlayerMasturbateExitCoroutine_003Ed__41 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public DanaPose currentDanaPose;

			public Action onDone;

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
			public _003CPlayerMasturbateExitCoroutine_003Ed__41(int _003C_003E1__state)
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
				//IL_0180: Expected I4, but got Obj
				//IL_0068: Expected Obj, but got I4
				//IL_01c3: Expected Obj, but got I4
				//IL_0107: Expected Obj, but got I8
				//IL_0121: Expected Obj, but got I8
				PlayerActionSequencer playerActionSequencer = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
					bool flag = playerController != null;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_0171;
					}
					bool flag2 = !flag;
					object obj = 0;
					if (!flag2)
					{
						_003C_003E4__this.RevertMasturbateOffset(playerController);
						if ((object)playerController == null)
						{
							goto IL_0171;
						}
						playerController.SetPose("Player_stand");
						playerController.SetBodyIndex(4);
						playerController.SetArm("Arm1");
						DanaPose danaPose = currentDanaPose;
						if (currentDanaPose <= DanaPose.C1)
						{
							object obj2 = 6442450944L;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v110 @ rdx_v10+48AF5C+v116 @ rax_v16 (Reception.Data.DanaPose)*4]");
							object obj3 = 0 + 6442450944L;
							Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v119 @ rcx_v16 (should have been resolved before IL gen)");
						}
						else
						{
							playerController.SetStandB4OffsetPixels(300f);
							obj = 0;
						}
					}
					playerActionSequencer.IsBusy = false;
					Action action = onDone;
					if (onDone != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v73.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
					}
				}
				return false;
				IL_0171:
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
		private sealed class _003CSexCumshotFapCoroutine_003Ed__37 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public DanaPose danaPose;

			private PlayerController _003Cplayer_003E5__2;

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
			public _003CSexCumshotFapCoroutine_003Ed__37(int _003C_003E1__state)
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
				Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 47 Invalid \"Jump target not found in method: 0x18048B407\"");
				return (byte)_003C_003E1__state != 0;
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
		private sealed class _003CTopChangeCoroutine_003Ed__13 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public Action onComplete;

			public DanaPose pose;

			private PlayerController _003Cplayer_003E5__2;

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
			public _003CTopChangeCoroutine_003Ed__13(int _003C_003E1__state)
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
				//IL_0199: Expected I4, but got I8
				//IL_02eb: Expected I4, but got Obj
				//IL_025c: Expected Obj, but got I8
				//IL_0276: Expected Obj, but got I8
				PlayerActionSequencer playerActionSequencer = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						playerActionSequencer.IsBusy = true;
						PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
						_003Cplayer_003E5__2 = playerController;
						if (!(_003Cplayer_003E5__2 != null))
						{
							playerActionSequencer.IsBusy = false;
							Action action = onComplete;
							if (onComplete != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v205.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
							}
							goto IL_0335;
						}
						if ((object)ReceptionSfxManager.Instance != null)
						{
							ReceptionSfxManager.Instance.PlayClothesOnOff();
						}
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetPose("Player_lean_1");
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm("Arm5");
								WaitForSeconds waitForSeconds = new WaitForSeconds(2f);
								_003C_003E2__current = waitForSeconds;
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
						goto IL_0335;
					}
					_003C_003E1__state = -1;
					if ((object)_003Cplayer_003E5__2 != null)
					{
						_003Cplayer_003E5__2.SetPose("Player_stand");
						if ((object)_003Cplayer_003E5__2 != null)
						{
							_003Cplayer_003E5__2.SetBodyIndex(4);
							if ((object)_003Cplayer_003E5__2 != null)
							{
								_003Cplayer_003E5__2.SetArm("Arm1");
								DanaPose danaPose = pose;
								if (pose <= DanaPose.C1)
								{
									object obj = 6442450944L;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v246 @ rdx_v8+48BB34+v102 @ rax_v10 (Reception.Data.DanaPose)*4]");
									object obj2 = 0 + 6442450944L;
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v252 @ rcx_v12 (should have been resolved before IL gen)");
								}
								else if ((object)_003Cplayer_003E5__2 == null)
								{
									goto IL_02dc;
								}
								_003Cplayer_003E5__2.SetStandB4OffsetPixels(300f);
								Action action2 = onComplete;
								if (onComplete != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v329.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								}
								if ((object)_003C_003E4__this != null)
								{
									playerActionSequencer.IsBusy = false;
									return false;
								}
							}
						}
					}
				}
				goto IL_02dc;
				IL_02dc:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0335:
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
		private sealed class _003CTouchSequenceCoroutine_003Ed__27 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public string touchId;

			public DanaPose dana;

			public Action onApplyEffect;

			private PlayerController _003Cplayer_003E5__2;

			private TouchPoseInfo _003Cinfo_003E5__3;

			private Transform _003CsexPoseGo_003E5__4;

			private Vector3 _003CoriginalPos_003E5__5;

			private bool _003CneedsOffset_003E5__6;

			private int _003CalternateCount_003E5__7;

			private int _003Ci_003E5__8;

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
			public _003CTouchSequenceCoroutine_003Ed__27(int _003C_003E1__state)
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
					if (_003C_003E1__state > 15)
					{
						break;
					}
					object obj = 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v56 @ rdx_v1+48CC58+v31 @ rax_v2 (System.Int32)*4]");
					object obj2 = 0 + 6442450944L;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v58 @ rcx_v3 (should have been resolved before IL gen)");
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
		private sealed class _003CVibrateArmRoutine_003Ed__28 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public PlayerActionSequencer _003C_003E4__this;

			public PlayerController player;

			public string armName;

			public int repeatCount;

			public float vibrateDuration;

			public float pauseDuration;

			public float amplitude;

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
			public _003CVibrateArmRoutine_003Ed__28(int _003C_003E1__state)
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
				//IL_0121: Expected I4, but got I8
				//IL_02c5: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_010d: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_009c: Expected I4, but got I8
				//IL_00ca: Expected VT, but got Ref
				//IL_0088: Expected I4, but got I8
				//IL_01f2: Expected VT, but got F4
				//IL_0236: Expected VT, but got Ref
				bool flag = _003C_003E1__state == 0;
				object obj3 = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						if (flag)
						{
							_003C_003E1__state = -1;
							if ((object)_003Crt_003E5__2 == null)
							{
								goto IL_02b7;
							}
							_003Crt_003E5__2.localPosition = (Vector3)(&obj3);
							WaitForSeconds waitForSeconds = new WaitForSeconds(pauseDuration);
							_003C_003E2__current = waitForSeconds;
							_003C_003E1__state = 3;
							goto IL_0315;
						}
						if ((nint)obj2 == 1)
						{
							int num = _003Ci_003E5__4 + 1;
							_003Ci_003E5__4 = num;
							_003C_003E1__state = -1;
							goto IL_02f2;
						}
					}
					else
					{
						_003C_003E1__state = -1;
					}
					goto IL_02e4;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					GameObject gameObject = _003C_003E4__this.FindActiveArmGameObject(player, armName);
					if (!(gameObject != null))
					{
						float seconds = default;
						WaitForSeconds waitForSeconds2 = new WaitForSeconds(seconds);
						float num2 = pauseDuration + vibrateDuration;
						seconds = num2 * (float)repeatCount;
						_003C_003E2__current = waitForSeconds2;
						_003C_003E1__state = 1;
						goto IL_0315;
					}
					if ((object)gameObject != null)
					{
						Transform transform = gameObject.transform;
						_003Crt_003E5__2 = transform;
						if ((object)_003Crt_003E5__2 != null)
						{
							Vector3 localPosition = _003Crt_003E5__2.localPosition;
							_003CoriginalPos_003E5__3 = (Vector3)localPosition.x;
							_ = localPosition.z;
							_003Ci_003E5__4 = 0;
							goto IL_02f2;
						}
					}
				}
				goto IL_02b7;
				IL_02b7:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_0315:
				return true;
				IL_02f2:
				if (_003Ci_003E5__4 >= repeatCount)
				{
					goto IL_02e4;
				}
				float randomness = default;
				bool snapping = default;
				bool fadeOut = default;
				ShakeRandomnessMode randomnessMode = default;
				Tweener t = _003Crt_003E5__2.DOShakePosition(vibrateDuration, (Vector3)(&obj3), 25, randomness, snapping, fadeOut, randomnessMode);
				YieldInstruction yieldInstruction = t.WaitForCompletion();
				_003C_003E2__current = yieldInstruction;
				_003C_003E1__state = 2;
				goto IL_0315;
				IL_02e4:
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

		private Vector3 masturbateBodyOrigPos;

		private Dictionary<string, Vector3> masturbateArmOrigPos;

		private bool masturbateOffsetApplied;

		public static PlayerActionSequencer Instance { get; private set; }

		public bool IsBusy { get; private set; }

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

		public void SetBusy(bool busy)
		{
			IsBusy = busy;
		}

		public void PlayBottomChangeSequence(DanaPose pose, bool isUndressing, Action onOutfitChange, Action onFinish)
		{
			Action action = default;
			if (!IsBusy)
			{
				_003CBottomChangeCoroutine_003Ed__11 obj = new _003CBottomChangeCoroutine_003Ed__11(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.pose = pose;
				obj.isUndressing = isUndressing;
				obj.onOutfitChange = onOutfitChange;
				obj.onFinish = action;
				Coroutine coroutine = StartCoroutine(obj);
			}
			else
			{
				if (onOutfitChange != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: onOutfitChange.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
				if (action != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v69.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
				}
			}
		}

		[IteratorStateMachine(typeof(_003CBottomChangeCoroutine_003Ed__11))]
		private IEnumerator BottomChangeCoroutine(DanaPose pose, bool isUndressing, Action onOutfitChange, Action onFinish)
		{
			_003CBottomChangeCoroutine_003Ed__11 obj = new _003CBottomChangeCoroutine_003Ed__11(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.pose = pose;
			obj.isUndressing = isUndressing;
			obj.onOutfitChange = onOutfitChange;
			Action onFinish2 = default;
			obj.onFinish = onFinish2;
			return obj;
		}

		public void PlayTopChangeSequence(DanaPose pose, bool isUndressing, Action onComplete)
		{
			if (!IsBusy)
			{
				_003CTopChangeCoroutine_003Ed__13 obj = new _003CTopChangeCoroutine_003Ed__13(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.pose = pose;
				obj.onComplete = onComplete;
				Coroutine coroutine = StartCoroutine(obj);
			}
			else if (onComplete != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: onComplete.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		[IteratorStateMachine(typeof(_003CTopChangeCoroutine_003Ed__13))]
		private IEnumerator TopChangeCoroutine(DanaPose pose, bool isUndressing, Action onComplete)
		{
			_003CTopChangeCoroutine_003Ed__13 obj = new _003CTopChangeCoroutine_003Ed__13(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.pose = pose;
			obj.onComplete = onComplete;
			return obj;
		}

		public void PlayInstantOutfitChange(Action onComplete)
		{
			if (!IsBusy)
			{
				_003CInstantCoroutine_003Ed__15 obj = new _003CInstantCoroutine_003Ed__15(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.onComplete = onComplete;
				Coroutine coroutine = StartCoroutine(obj);
			}
			else if (onComplete != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: onComplete.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		[IteratorStateMachine(typeof(_003CInstantCoroutine_003Ed__15))]
		private IEnumerator InstantCoroutine(Action onComplete)
		{
			_003CInstantCoroutine_003Ed__15 obj = new _003CInstantCoroutine_003Ed__15(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.onComplete = onComplete;
			return obj;
		}

		public unsafe static (int, string, string) GetSquatBottomMapping(DanaPose pose)
		{
			//IL_007b: Expected VT, but got I4
			//IL_0012: Expected Obj, but got I8
			//IL_002c: Expected Obj, but got I8
			IntPtr intPtr = default;
			if ((nint)intPtr <= 6)
			{
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rdx_v2+481D9C+methodInfo @ rdx (Il2CppMethodInfo)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v49 @ rcx_v4 (should have been resolved before IL gen)");
			}
			((DanaPose*)(int)pose)->value__ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180BA3960");
			return ((int, string, string))pose;
		}

		public static int GetSquatStandbyBodyIndex()
		{
			return 4;
		}

		public void PlayOrderSequence(DanaPose currentPose, DanaPose targetPose, Action onApplyEffect)
		{
			if (!IsBusy)
			{
				_003COrderSequenceCoroutine_003Ed__19 obj = new _003COrderSequenceCoroutine_003Ed__19(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.currentPose = currentPose;
				obj.targetPose = targetPose;
				obj.onApplyEffect = onApplyEffect;
				Coroutine coroutine = StartCoroutine(obj);
			}
			else if (onApplyEffect != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: onApplyEffect.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		[IteratorStateMachine(typeof(_003COrderSequenceCoroutine_003Ed__19))]
		private IEnumerator OrderSequenceCoroutine(DanaPose currentPose, DanaPose targetPose, Action onApplyEffect)
		{
			_003COrderSequenceCoroutine_003Ed__19 obj = new _003COrderSequenceCoroutine_003Ed__19(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.currentPose = currentPose;
			obj.targetPose = targetPose;
			obj.onApplyEffect = onApplyEffect;
			return obj;
		}

		public void PlayOrderRefusedSequence(DanaPose currentPose, Action onApplyEffect)
		{
			if (!IsBusy)
			{
				_003COrderRefusedCoroutine_003Ed__21 obj = new _003COrderRefusedCoroutine_003Ed__21(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.currentPose = currentPose;
				obj.onApplyEffect = onApplyEffect;
				Coroutine coroutine = StartCoroutine(obj);
			}
			else if (onApplyEffect != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: onApplyEffect.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		[IteratorStateMachine(typeof(_003COrderRefusedCoroutine_003Ed__21))]
		private IEnumerator OrderRefusedCoroutine(DanaPose currentPose, Action onApplyEffect)
		{
			_003COrderRefusedCoroutine_003Ed__21 obj = new _003COrderRefusedCoroutine_003Ed__21(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.currentPose = currentPose;
			obj.onApplyEffect = onApplyEffect;
			return obj;
		}

		public static string GetCommandArmForPose(DanaPose pose)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6B64]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 38 Invalid \"Jump target not found in method: 0x180481BC8\"");
			return "Arm1";
		}

		public static float GetStandOffsetForPose(DanaPose pose)
		{
			//IL_002a: Expected Obj, but got I8
			//IL_0044: Expected Obj, but got I8
			if (pose <= DanaPose.C1)
			{
				object obj = 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v15 @ rdx_v1+481E08+pose @ rcx (Reception.Data.DanaPose)*4]");
				object obj2 = 0 + 6442450944L;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v17 @ rcx_v2 (should have been resolved before IL gen)");
			}
			return 300f;
		}

		public static float GetSexPoseXOffset(DanaPose danaPose)
		{
			//IL_000e: Expected Obj, but got I4
			//IL_0025: Unknown result type (might be due to invalid IL or missing references)
			//IL_002a: Expected Obj, but got Unknown
			//IL_0080: Expected F4, but got I4
			//IL_0041: Unknown result type (might be due to invalid IL or missing references)
			//IL_0046: Expected Obj, but got Unknown
			object obj = danaPose + -3;
			object obj2 = default;
			if (obj2 == null)
			{
				object obj3 = obj - 1;
				if (obj2 == null)
				{
					object obj4 = obj3 - 1;
					if (obj2 != null || (nint)obj4 == 1)
					{
						return 0.5f;
					}
				}
				return 0f;
			}
			return 2.5f;
		}

		[IteratorStateMachine(typeof(_003CDickBackCoroutine_003Ed__25))]
		private IEnumerator DickBackCoroutine(PlayerController player, DanaPose dana, TouchPoseInfo info)
		{
			_003CDickBackCoroutine_003Ed__25 obj = new _003CDickBackCoroutine_003Ed__25(0);
			obj._003C_003E1__state = 0;
			obj.player = player;
			obj.dana = dana;
			obj.info = info;
			return obj;
		}

		public void PlayTouchSequence(string touchId, DanaPose dana, Action onApplyEffect)
		{
			if (!IsBusy)
			{
				_003CTouchSequenceCoroutine_003Ed__27 obj = new _003CTouchSequenceCoroutine_003Ed__27(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.touchId = touchId;
				obj.dana = dana;
				obj.onApplyEffect = onApplyEffect;
				Coroutine coroutine = StartCoroutine(obj);
			}
			else if (onApplyEffect != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: onApplyEffect.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		[IteratorStateMachine(typeof(_003CTouchSequenceCoroutine_003Ed__27))]
		private IEnumerator TouchSequenceCoroutine(string touchId, DanaPose dana, Action onApplyEffect)
		{
			_003CTouchSequenceCoroutine_003Ed__27 obj = new _003CTouchSequenceCoroutine_003Ed__27(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.touchId = touchId;
			obj.dana = dana;
			obj.onApplyEffect = onApplyEffect;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CVibrateArmRoutine_003Ed__28))]
		private IEnumerator VibrateArmRoutine(PlayerController player, string armName, int repeatCount, float vibrateDuration = 0.2f, float pauseDuration = 0.8f, float amplitude = 0.02f)
		{
			_003CVibrateArmRoutine_003Ed__28 obj = new _003CVibrateArmRoutine_003Ed__28(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.player = player;
			obj.armName = armName;
			float vibrateDuration2 = default;
			obj.vibrateDuration = vibrateDuration2;
			float amplitude2 = default;
			obj.amplitude = amplitude2;
			float pauseDuration2 = default;
			obj.pauseDuration = pauseDuration2;
			obj.repeatCount = repeatCount;
			return obj;
		}

		private unsafe GameObject FindActiveArmGameObject(PlayerController player, string armName)
		{
			//IL_0154: Expected VT, but got Ref
			//IL_01d8: Expected I, but got Obj
			bool flag = (object)player == null;
			List<BodyArmGroup> list = (List<BodyArmGroup>)(object)this;
			if (!flag)
			{
				PoseGroup currentPose = player.GetCurrentPose();
				if (currentPose != null && !currentPose.isSingleImage && player.CurrentBodyIndex >= 0)
				{
					list = currentPose.bodyGroups;
					if (currentPose.bodyGroups == null)
					{
						goto IL_0206;
					}
					if (player.CurrentBodyIndex < list._size)
					{
						BodyArmGroup bodyArmGroup = currentPose.bodyGroups[player.CurrentBodyIndex];
						if (bodyArmGroup == null || bodyArmGroup.arms == null)
						{
							goto IL_0206;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						nint num = 0;
						List<object>.Enumerator enumerator = default;
						GameObject gameObject = default;
						while (enumerator.MoveNext())
						{
							bool flag2 = (object)gameObject == null;
							List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
							if (!flag2)
							{
								if (gameObject.activeSelf)
								{
									if ((object)gameObject == null)
									{
										throw new NullReferenceException();
									}
									string actual = gameObject.name;
									bool flag3 = SingleSlot.NameMatches(actual, armName);
									bool flag4 = !flag3;
									num = unchecked((nint)null);
									if (!flag4)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
										return gameObject;
									}
								}
								continue;
							}
							throw new NullReferenceException();
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
					}
				}
				return null;
			}
			goto IL_0206;
			IL_0206:
			throw new NullReferenceException();
		}

		public void PlayPlayerMasturbateSequence(Action onSequenceDone)
		{
			if (!IsBusy)
			{
				_003CPlayerMasturbateCoroutine_003Ed__34 obj = new _003CPlayerMasturbateCoroutine_003Ed__34(0);
				obj._003C_003E1__state = 0;
				obj._003C_003E4__this = this;
				obj.onSequenceDone = onSequenceDone;
				Coroutine coroutine = StartCoroutine(obj);
			}
			else if (onSequenceDone != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: onSequenceDone.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
		}

		[IteratorStateMachine(typeof(_003CPlayerMasturbateCoroutine_003Ed__34))]
		private IEnumerator PlayerMasturbateCoroutine(Action onSequenceDone)
		{
			_003CPlayerMasturbateCoroutine_003Ed__34 obj = new _003CPlayerMasturbateCoroutine_003Ed__34(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.onSequenceDone = onSequenceDone;
			return obj;
		}

		private unsafe void ApplyMasturbateOffset(PlayerController player, DanaPose danaPose)
		{
			//IL_00ca: Expected Obj, but got I8
			//IL_00e4: Expected Obj, but got I8
			//IL_015b: Expected VT, but got F4
			//IL_01c3: Expected VT, but got Ref
			//IL_0236: Expected Obj, but got Ref
			//IL_0399: Expected Obj, but got Ref
			//IL_03b9: Expected VT, but got Ref
			//IL_0421: Expected Obj, but got Ref
			//IL_043c: Expected VT, but got Ref
			if ((object)player != null)
			{
				PoseGroup currentPose = player.GetCurrentPose();
				if (currentPose == null)
				{
					return;
				}
				List<BodyArmGroup> bodyGroups = currentPose.bodyGroups;
				if (currentPose.bodyGroups != null)
				{
					if (bodyGroups._size == 0)
					{
						return;
					}
					BodyArmGroup bodyArmGroup = default;
					if (danaPose <= DanaPose.C1)
					{
						object obj = 6442450944L;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v517 @ r8_v24+4815F0+danaPose @ r8 (Reception.Data.DanaPose)*4]");
						object obj2 = 0 + 6442450944L;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v522 @ rcx_v40 (should have been resolved before IL gen)");
					}
					else
					{
						bodyArmGroup = currentPose.bodyGroups[0];
						if (bodyArmGroup == null)
						{
							goto IL_0450;
						}
					}
					if ((object)bodyArmGroup.body != null)
					{
						Transform transform = bodyArmGroup.body.transform;
						if ((object)transform != null)
						{
							Vector3 localPosition = transform.localPosition;
							masturbateBodyOrigPos = (Vector3)localPosition.x;
							_ = localPosition.z;
							if ((object)bodyArmGroup.body != null)
							{
								Transform transform2 = bodyArmGroup.body.transform;
								if ((object)transform2 != null)
								{
									object obj3 = default;
									transform2.localPosition = (Vector3)(&obj3);
									if (masturbateArmOrigPos != null)
									{
										masturbateArmOrigPos.Clear();
										if (bodyArmGroup.arms != null)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
											List<object>.Enumerator enumerator = default;
											UnityEngine.Object obj4 = default;
											object obj5 = default;
											float num = default;
											object obj6 = default;
											while (true)
											{
												Dictionary<object, Vector3> dictionary;
												if (enumerator.MoveNext())
												{
													bool flag = (object)obj4 == null;
													string text = (string)(&enumerator);
													if (!flag)
													{
														string actual = obj4.name;
														if (!SingleSlot.NameMatches(actual, "Arm8-1"))
														{
															if ((object)obj4 == null)
															{
																throw new NullReferenceException();
															}
															string actual2 = obj4.name;
															if (!SingleSlot.NameMatches(actual2, "Arm8-2"))
															{
																string actual3 = obj4.name;
																if (!SingleSlot.NameMatches(actual3, "Arm8-3"))
																{
																	continue;
																}
																dictionary = (Dictionary<object, Vector3>)(object)masturbateArmOrigPos;
																goto IL_0339;
															}
														}
														bool flag2 = (object)obj4 == null;
														dictionary = (Dictionary<object, Vector3>)(object)masturbateArmOrigPos;
														if (!flag2)
														{
															goto IL_0339;
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
												masturbateOffsetApplied = true;
												return;
												IL_0339:
												string key = obj4.name;
												Transform transform3 = ((GameObject)obj4).transform;
												if ((object)transform3 != null)
												{
													Vector3 localPosition2 = transform3.localPosition;
													bool flag3 = dictionary == null;
													string text = (string)(&obj5);
													if (!flag3)
													{
														dictionary[key] = (Vector3)(&num);
														Transform transform4 = ((GameObject)obj4).transform;
														string key2 = obj4.name;
														if (masturbateArmOrigPos != null)
														{
															Vector3 vector = ((Dictionary<object, Vector3>)(object)masturbateArmOrigPos)[(object)key2];
															bool flag4 = (object)transform4 == null;
															text = (string)(&obj3);
															if (flag4)
															{
																break;
															}
															transform4.localPosition = (Vector3)(&obj6);
															continue;
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												throw new NullReferenceException();
											}
											throw new NullReferenceException();
										}
									}
								}
							}
						}
					}
				}
			}
			goto IL_0450;
			IL_0450:
			throw new NullReferenceException();
		}

		private unsafe void RevertMasturbateOffset(PlayerController player)
		{
			//IL_0138: Expected VT, but got Ref
			//IL_0182: Expected Obj, but got Ref
			//IL_0242: Expected VT, but got Ref
			if (!masturbateOffsetApplied)
			{
				return;
			}
			if ((object)player != null)
			{
				PoseGroup currentPose = player.GetCurrentPose();
				if (currentPose == null)
				{
					goto IL_02b8;
				}
				List<BodyArmGroup> bodyGroups = currentPose.bodyGroups;
				if (currentPose.bodyGroups != null)
				{
					if (bodyGroups._size <= 0)
					{
						goto IL_02b8;
					}
					BodyArmGroup bodyArmGroup = currentPose.bodyGroups[0];
					if (bodyArmGroup != null && (object)bodyArmGroup.body != null)
					{
						Transform transform = bodyArmGroup.body.transform;
						if ((object)transform != null)
						{
							Vector3 vector = default;
							transform.localPosition = (Vector3)(&vector);
							if (bodyArmGroup.arms != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
								List<object>.Enumerator enumerator = default;
								UnityEngine.Object obj = default;
								while (enumerator.MoveNext())
								{
									bool flag = (object)obj == null;
									Dictionary<object, Vector3> dictionary = (Dictionary<object, Vector3>)(&enumerator);
									if (!flag)
									{
										string key = obj.name;
										if (masturbateArmOrigPos != null)
										{
											if (((Dictionary<object, Vector3>)(object)masturbateArmOrigPos).TryGetValue((object)key, out Vector3 _))
											{
												if ((object)obj == null)
												{
													throw new NullReferenceException();
												}
												Transform transform2 = ((GameObject)obj).transform;
												if ((object)transform2 == null)
												{
													throw new NullReferenceException();
												}
												transform2.localPosition = (Vector3)(&vector);
											}
											continue;
										}
										throw new NullReferenceException();
									}
									throw new NullReferenceException();
								}
								((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
								goto IL_02b8;
							}
						}
					}
				}
			}
			goto IL_0272;
			IL_0272:
			throw new NullReferenceException();
			IL_02b8:
			if (masturbateArmOrigPos != null)
			{
				masturbateArmOrigPos.Clear();
				masturbateOffsetApplied = false;
				return;
			}
			goto IL_0272;
		}

		[IteratorStateMachine(typeof(_003CSexCumshotFapCoroutine_003Ed__37))]
		public IEnumerator SexCumshotFapCoroutine(DanaPose danaPose)
		{
			_003CSexCumshotFapCoroutine_003Ed__37 obj = new _003CSexCumshotFapCoroutine_003Ed__37(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.danaPose = danaPose;
			return obj;
		}

		public void EndSexCumshotFap()
		{
			PlayerController playerController = UnityEngine.Object.FindFirstObjectByType<PlayerController>();
			if (playerController != null)
			{
				RevertMasturbateOffset(playerController);
			}
		}

		public void PlayPlayerMasturbateCumshotSequence(Action onDone)
		{
			_003CPlayerMasturbateCumshotCoroutine_003Ed__40 obj = new _003CPlayerMasturbateCumshotCoroutine_003Ed__40(0);
			obj._003C_003E1__state = 0;
			obj.onDone = onDone;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CPlayerMasturbateCumshotCoroutine_003Ed__40))]
		private IEnumerator PlayerMasturbateCumshotCoroutine(Action onDone)
		{
			_003CPlayerMasturbateCumshotCoroutine_003Ed__40 obj = new _003CPlayerMasturbateCumshotCoroutine_003Ed__40(0);
			obj._003C_003E1__state = 0;
			obj.onDone = onDone;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CPlayerMasturbateExitCoroutine_003Ed__41))]
		private IEnumerator PlayerMasturbateExitCoroutine(DanaPose currentDanaPose, Action onDone)
		{
			_003CPlayerMasturbateExitCoroutine_003Ed__41 obj = new _003CPlayerMasturbateExitCoroutine_003Ed__41(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.currentDanaPose = currentDanaPose;
			obj.onDone = onDone;
			return obj;
		}

		public void PlayPlayerMasturbateExitSequence(DanaPose currentDanaPose, Action onDone)
		{
			_003CPlayerMasturbateExitCoroutine_003Ed__41 obj = new _003CPlayerMasturbateExitCoroutine_003Ed__41(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.currentDanaPose = currentDanaPose;
			obj.onDone = onDone;
			Coroutine coroutine = StartCoroutine(obj);
		}

		public PlayerActionSequencer()
		{
			//IL_001f: Expected I, but got Obj
			nint num = (nint)typeof(Vector3);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v46 @ rax_v3 (Il2CppClass<UnityEngine.Vector3>)+B8]");
			nint num2 = 0;
			masturbateBodyOrigPos = Vector3.zero;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rcx_v3 (Il2CppStaticFields<UnityEngine.Vector3>)+8]");
			_ = 0;
			Dictionary<string, Vector3> dictionary = new Dictionary<string, Vector3>();
			masturbateArmOrigPos = dictionary;
		}
	}
}

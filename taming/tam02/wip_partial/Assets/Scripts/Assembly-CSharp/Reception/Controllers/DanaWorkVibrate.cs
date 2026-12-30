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
	public class DanaWorkVibrate : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CVibrateLoop_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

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
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private unsafe bool MoveNext()
			{
				//IL_015f: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_0516: Expected I4, but got Obj
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_00ef: Expected I4, but got I8
				//IL_0048: Unknown result type (might be due to invalid IL or missing references)
				//IL_004d: Expected Obj, but got Unknown
				//IL_011d: Expected VT, but got Ref
				//IL_00db: Expected I4, but got I8
				//IL_0095: Expected I4, but got I8
				//IL_00a7: Expected VT, but got I4
				//IL_047c: Expected VT, but got Ref
				//IL_0439: Expected VT, but got F4
				//IL_0398: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				object obj4 = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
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
									return false;
								}
								_003C_003E1__state = -1;
								_003Crt_003E5__2 = null;
								_003CoriginalPos_003E5__3 = (Vector3)0;
								_ = 0;
								goto IL_053a;
							}
							int num = _003Ci_003E5__4 + 1;
							_003Ci_003E5__4 = num;
							_003C_003E1__state = -1;
							goto IL_0559;
						}
						_003C_003E1__state = -1;
						if ((object)_003Crt_003E5__2 == null)
						{
							goto IL_0508;
						}
						_003Crt_003E5__2.localPosition = (Vector3)(&obj4);
						WaitForSeconds waitForSeconds = new WaitForSeconds(0.35f);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 3;
						goto IL_05b6;
					}
				}
				_003C_003E1__state = -1;
				goto IL_053a;
				IL_0559:
				if (_003Ci_003E5__4 < 2)
				{
					float randomness = default;
					bool snapping = default;
					bool fadeOut = default;
					ShakeRandomnessMode randomnessMode = default;
					Tweener t = _003Crt_003E5__2.DOShakePosition(0.15f, (Vector3)(&obj4), 2, randomness, snapping, fadeOut, randomnessMode);
					YieldInstruction yieldInstruction = t.WaitForCompletion();
					_003C_003E2__current = yieldInstruction;
					_003C_003E1__state = 2;
				}
				else
				{
					WaitForSeconds waitForSeconds2 = new WaitForSeconds(5f);
					_003C_003E2__current = waitForSeconds2;
					_003C_003E1__state = 4;
				}
				goto IL_05b6;
				IL_039d:
				UnityEngine.Object obj5 = null;
				goto IL_03a7;
				IL_05b6:
				return true;
				IL_0508:
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_03a7:
				if (obj5 != null)
				{
					if ((object)obj5 != null)
					{
						Transform transform = ((GameObject)obj5).transform;
						_003Crt_003E5__2 = transform;
						if ((object)_003Crt_003E5__2 != null)
						{
							Vector3 localPosition = _003Crt_003E5__2.localPosition;
							_003CoriginalPos_003E5__3 = (Vector3)localPosition.x;
							_ = localPosition.z;
							_003Ci_003E5__4 = 0;
							goto IL_0559;
						}
					}
					goto IL_0508;
				}
				WaitForSeconds waitForSeconds3 = new WaitForSeconds(0.5f);
				_003C_003E2__current = waitForSeconds3;
				_003C_003E1__state = 1;
				goto IL_05b6;
				IL_053a:
				if ((object)_003C_003E4__this != null)
				{
					DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
					if ((object)danaController != null)
					{
						DanaPoseState danaPoseState = danaController.State;
						if (danaController.State != null && danaPoseState.armSlot != null)
						{
							SingleSlot armSlot = danaPoseState.armSlot;
							if (!string.IsNullOrEmpty(armSlot.CurrentName))
							{
								DanaPoseState danaPoseState2 = danaController.State;
								if (danaController.State != null)
								{
									SingleSlot armSlot2 = danaPoseState2.armSlot;
									if (danaPoseState2.armSlot != null)
									{
										if (armSlot2.parent != null)
										{
											bool flag2 = (object)armSlot2.parent == null;
											int num2 = 0;
											Transform transform2 = null;
											if (flag2)
											{
												goto IL_0508;
											}
											while (true)
											{
												int childCount = armSlot2.parent.childCount;
												if ((nint)transform2 >= childCount)
												{
													break;
												}
												Transform child = armSlot2.parent.GetChild(num2);
												if ((object)child != null)
												{
													GameObject gameObject = child.gameObject;
													if ((object)gameObject != null)
													{
														if (!gameObject.activeSelf)
														{
															goto IL_0382;
														}
														string name = gameObject.name;
														bool flag3 = SingleSlot.NameMatches(name, armSlot.CurrentName);
														obj5 = gameObject;
														if (!flag3)
														{
															goto IL_0382;
														}
														goto IL_03a7;
													}
												}
												goto IL_0508;
												IL_0382:
												num2++;
												transform2 = (Transform)num2;
											}
										}
										goto IL_039d;
									}
								}
								goto IL_0508;
							}
						}
					}
					goto IL_039d;
				}
				goto IL_0508;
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

		private Coroutine running;

		public static DanaWorkVibrate Instance { get; private set; }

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

		private void Update()
		{
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null)
			{
				return;
			}
			bool flag2;
			if (gameState.isWorkFocused && gameState.currentDanaPose != DanaPose.C && !gameState.isCoveringBoobs && !gameState.isCoveringAss && !gameState.isCoveringManko && !gameState.isDisturbed && !gameState.isOrgasming && !gameState.isAfterOrgasm)
			{
				bool flag = !gameState.vibeMeltdown;
				flag2 = flag;
			}
			else
			{
				flag2 = false;
			}
			if (flag2)
			{
				if (running == null)
				{
					_003CVibrateLoop_003Ed__7 obj = new _003CVibrateLoop_003Ed__7(0);
					obj._003C_003E1__state = 0;
					obj._003C_003E4__this = this;
					Coroutine coroutine = StartCoroutine(obj);
					running = coroutine;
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
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private GameObject FindActiveArmGameObject()
		{
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			GameObject gameObject;
			if ((object)danaController != null)
			{
				DanaPoseState danaPoseState = danaController.State;
				if (danaController.State != null && danaPoseState.armSlot != null)
				{
					SingleSlot armSlot = danaPoseState.armSlot;
					if (!string.IsNullOrEmpty(armSlot.CurrentName))
					{
						DanaPoseState danaPoseState2 = danaController.State;
						if (danaController.State != null)
						{
							SingleSlot armSlot2 = danaPoseState2.armSlot;
							if (danaPoseState2.armSlot != null)
							{
								if (armSlot2.parent != null)
								{
									bool flag = (object)armSlot2.parent == null;
									int num = 0;
									int num2 = 0;
									if (flag)
									{
										goto IL_0244;
									}
									while (true)
									{
										int childCount = armSlot2.parent.childCount;
										if (num >= childCount)
										{
											break;
										}
										Transform child = armSlot2.parent.GetChild(num2);
										if ((object)child != null)
										{
											gameObject = child.gameObject;
											if ((object)gameObject != null)
											{
												if (!gameObject.activeSelf)
												{
													goto IL_021a;
												}
												string actual = gameObject.name;
												if (!SingleSlot.NameMatches(actual, armSlot.CurrentName))
												{
													goto IL_021a;
												}
												goto IL_0288;
											}
										}
										goto IL_0244;
										IL_021a:
										num2++;
										num = num2;
									}
								}
								goto IL_023a;
							}
						}
						goto IL_0244;
					}
				}
			}
			goto IL_023a;
			IL_023a:
			gameObject = null;
			goto IL_0288;
			IL_0244:
			return (GameObject)(object)new NullReferenceException();
			IL_0288:
			return gameObject;
		}
	}
}

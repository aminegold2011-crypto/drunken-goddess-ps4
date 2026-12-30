using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using DG.Tweening;
using DG.Tweening.Core;
using DG.Tweening.Plugins.Options;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public class DanaAssShakeVisual : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CAlternateLoop_003Ed__9 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaAssShakeVisual _003C_003E4__this;

			private int _003Ctoggle_003E5__2;

			private DanaController _003Cdana_003E5__3;

			private string _003CtargetName_003E5__4;

			private SpriteRenderer _003Csr_003E5__5;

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
			public _003CAlternateLoop_003Ed__9(int _003C_003E1__state)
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
				//IL_0251: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_01e5: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_0277: Expected I4, but got Obj
				//IL_00b8: Expected I4, but got I8
				//IL_05ab: Expected I4, but got Obj
				//IL_0078: Expected I4, but got I8
				//IL_0114: Expected VT, but got Ref
				//IL_061e: Expected Obj, but got VT
				//IL_0535: Expected VT, but got Ref
				DanaAssShakeVisual danaAssShakeVisual = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				DanaPoseState danaPoseState;
				object obj3 = default;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						object obj2 = obj - 1;
						if (!flag)
						{
							if ((nint)obj2 != 1)
							{
								goto IL_0597;
							}
							DanaController danaController = _003Cdana_003E5__3;
							_003C_003E1__state = -1;
							if ((object)_003Cdana_003E5__3 != null)
							{
								danaPoseState = danaController.State;
								goto IL_05d4;
							}
						}
						else
						{
							_003C_003E1__state = -1;
							if ((object)_003C_003E4__this != null && (object)_003Csr_003E5__5 != null)
							{
								Color color = _003Csr_003E5__5.color;
								_003Csr_003E5__5.color = (Color)(&obj3);
								DanaController danaController2 = _003Cdana_003E5__3;
								if ((object)_003Cdana_003E5__3 != null)
								{
									danaPoseState = danaController2.State;
									goto IL_05d4;
								}
							}
						}
						goto IL_059d;
					}
					_003C_003E1__state = -1;
					TweenerCore<Color, Color, ColorOptions> t = _003Csr_003E5__5.DOFade(0f, 0.25f);
					TweenerCore<Color, Color, ColorOptions> t2 = t.SetEase(Ease.InOutSine);
					YieldInstruction yieldInstruction = t2.WaitForCompletion();
					_003C_003E2__current = yieldInstruction;
					_003C_003E1__state = 2;
					return true;
				}
				_003C_003E1__state = -1;
				_003Ctoggle_003E5__2 = 0;
				int num = 0;
				goto IL_0684;
				IL_0597:
				return false;
				IL_05d4:
				if (danaPoseState == null || danaPoseState.spermOnDress == null)
				{
					goto IL_059d;
				}
				danaPoseState.spermOnDress.Set(_003CtargetName_003E5__4, active: false);
				int num2 = 1 - _003Ctoggle_003E5__2;
				_003Ctoggle_003E5__2 = num2;
				_003Cdana_003E5__3 = null;
				_003CtargetName_003E5__4 = null;
				_003Csr_003E5__5 = null;
				num = 0;
				goto IL_0684;
				IL_0684:
				GameStateManager gameStateManager = GameStateManager.Instance;
				if ((object)GameStateManager.Instance != null)
				{
					num = (int)gameStateManager.State;
				}
				DanaController danaController3 = UnityEngine.Object.FindFirstObjectByType<DanaController>();
				_003Cdana_003E5__3 = danaController3;
				if (num != 0)
				{
					DanaController danaController4 = _003Cdana_003E5__3;
					if ((object)_003Cdana_003E5__3 != null)
					{
						DanaPoseState danaPoseState2 = danaController4.State;
						if (danaController4.State != null && danaPoseState2.spermOnDress != null)
						{
							if ((object)_003C_003E4__this != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A9D]");
								if ((nint)0 == 0)
								{
									_ = 1;
								}
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rbx_v2 (System.Int32)+64]");
								(int, int) tuple = OutfitHelper.ToIndices(OutfitState.Top1Bot2);
								object obj4 = tuple >> 32;
								string text;
								if ((nint)obj4 != 2)
								{
									bool flag2 = (nint)obj4 == 1;
									text = "sita1";
									if (!flag2)
									{
										text = "sita0";
									}
								}
								else
								{
									text = "sita2";
								}
								if (danaAssShakeVisual.currentSitaToken != text)
								{
									_003C_003E4__this.ClearShakeAttachments();
									danaAssShakeVisual.currentSitaToken = text;
								}
								bool flag3 = _003Ctoggle_003E5__2 == 0;
								string text2 = "ShakeAss1_";
								if (!flag3)
								{
									text2 = "ShakeAss2_";
								}
								string text3 = text2 + text;
								_003CtargetName_003E5__4 = text3;
								DanaController danaController5 = _003Cdana_003E5__3;
								if ((object)_003Cdana_003E5__3 != null)
								{
									DanaPoseState danaPoseState3 = danaController5.State;
									if (danaController5.State != null && danaPoseState3.spermOnDress != null)
									{
										danaPoseState3.spermOnDress.Set(_003CtargetName_003E5__4, active: true);
										SpriteRenderer spriteRenderer = _003C_003E4__this.FindShakeAssSprite(_003Cdana_003E5__3, _003CtargetName_003E5__4);
										_003Csr_003E5__5 = spriteRenderer;
										if (!(_003Csr_003E5__5 != null))
										{
											WaitForSeconds waitForSeconds = new WaitForSeconds(0.5f);
											_003C_003E2__current = waitForSeconds;
											_003C_003E1__state = 3;
											return true;
										}
										if ((object)_003Csr_003E5__5 != null)
										{
											Color color2 = _003Csr_003E5__5.color;
											_003Csr_003E5__5.color = (Color)(&obj3);
											TweenerCore<Color, Color, ColorOptions> t3 = _003Csr_003E5__5.DOFade(1f, 0.25f);
											TweenerCore<Color, Color, ColorOptions> t4 = t3.SetEase(Ease.InOutSine);
											YieldInstruction yieldInstruction2 = t4.WaitForCompletion();
											_003C_003E2__current = yieldInstruction2;
											_003C_003E1__state = 1;
											return true;
										}
									}
								}
							}
							goto IL_059d;
						}
					}
				}
				goto IL_0597;
				IL_059d:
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

		private Coroutine running;

		private string currentSitaToken;

		private const float FADE_DURATION = 0.25f;

		public static DanaAssShakeVisual Instance { get; private set; }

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
			if (gameState.isAssShaking)
			{
				if (running == null)
				{
					_003CAlternateLoop_003Ed__9 obj = new _003CAlternateLoop_003Ed__9(0);
					obj._003C_003E1__state = 0;
					obj._003C_003E4__this = this;
					Coroutine coroutine = StartCoroutine(obj);
					running = coroutine;
					return;
				}
				if (gameState.isAssShaking)
				{
					return;
				}
			}
			if (running != null)
			{
				StopCoroutine(running);
				running = null;
				ClearShakeAttachments();
			}
		}

		[IteratorStateMachine(typeof(_003CAlternateLoop_003Ed__9))]
		private IEnumerator AlternateLoop()
		{
			_003CAlternateLoop_003Ed__9 obj = new _003CAlternateLoop_003Ed__9(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private SpriteRenderer FindShakeAssSprite(DanaController dana, string name)
		{
			UnityEngine.Object obj;
			if ((object)dana != null)
			{
				DanaPoseState danaPoseState = dana.State;
				if (dana.State != null)
				{
					MultiToggle spermOnDress = danaPoseState.spermOnDress;
					if (danaPoseState.spermOnDress != null)
					{
						obj = spermOnDress.parent;
						goto IL_007f;
					}
				}
			}
			obj = null;
			goto IL_007f;
			IL_007f:
			if (!(obj != null))
			{
				goto IL_01db;
			}
			if ((object)dana != null)
			{
				DanaPoseState danaPoseState2 = dana.State;
				if (dana.State != null)
				{
					MultiToggle spermOnDress2 = danaPoseState2.spermOnDress;
					if (danaPoseState2.spermOnDress != null)
					{
						bool flag = (object)spermOnDress2.parent == null;
						int num = 0;
						int num2 = 0;
						if (!flag)
						{
							while (true)
							{
								int childCount = spermOnDress2.parent.childCount;
								if (num2 >= childCount)
								{
									break;
								}
								Transform child = spermOnDress2.parent.GetChild(num);
								if ((object)child != null)
								{
									string actual = child.name;
									if (!SingleSlot.NameMatches(actual, name))
									{
										num++;
										num2 = num;
										continue;
									}
									return child.GetComponent<SpriteRenderer>();
								}
								goto IL_01e5;
							}
							goto IL_01db;
						}
					}
				}
			}
			goto IL_01e5;
			IL_01e5:
			return (SpriteRenderer)(object)new NullReferenceException();
			IL_01db:
			return null;
		}

		private unsafe void SetSpriteAlpha(SpriteRenderer sr, float alpha)
		{
			//IL_001a: Expected VT, but got Ref
			Color color = sr.color;
			object obj = default;
			sr.color = (Color)(&obj);
		}

		private unsafe void ClearShakeAttachments()
		{
			//IL_00cd: Expected VT, but got Ref
			//IL_0160: Expected VT, but got Ref
			DanaController danaController = UnityEngine.Object.FindFirstObjectByType<DanaController>();
			if ((object)danaController == null)
			{
				return;
			}
			DanaPoseState danaPoseState = danaController.State;
			if (danaController.State == null || danaPoseState.spermOnDress == null)
			{
				return;
			}
			List<string> activeNames = danaPoseState.spermOnDress.GetActiveNames();
			List<string> list = (List<string>)(object)new List<object>(activeNames);
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			string text = default;
			string text2 = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					bool flag = text == null;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag)
					{
						if (text.StartsWith("ShakeAss"))
						{
							SpriteRenderer spriteRenderer = FindShakeAssSprite(danaController, text);
							if (spriteRenderer != null)
							{
								Color color = spriteRenderer.color;
								spriteRenderer.color = (Color)(&text2);
							}
							DanaPoseState danaPoseState2 = danaController.State;
							if (danaController.State == null)
							{
								throw new NullReferenceException();
							}
							if (danaPoseState2.spermOnDress == null)
							{
								break;
							}
							danaPoseState2.spermOnDress.Set(text, active: false);
						}
						continue;
					}
					throw new NullReferenceException();
				}
				((List<string>.Enumerator*)(&enumerator))->Dispose();
				return;
			}
			throw new NullReferenceException();
		}

		private string GetSitaToken(OutfitState outfit)
		{
			//IL_0088: Expected Obj, but got VT
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6A9D]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			(int, int) tuple = OutfitHelper.ToIndices(outfit);
			object obj = tuple >> 32;
			if ((nint)obj != 2)
			{
				bool flag = (nint)obj == 1;
				string result = "sita1";
				if (!flag)
				{
					result = "sita0";
				}
				return result;
			}
			return "sita2";
		}
	}
}

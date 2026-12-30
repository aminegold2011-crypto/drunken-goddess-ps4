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
using Debug = UnityEngine.Debug;

namespace Reception.Controllers
{
	public class DanaController : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003COutfitFadeRoutine_003Ed__59 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SpriteRenderer[] renderers;

			public DanaController _003C_003E4__this;

			public float to;

			public GameObject go;

			public bool deactivateAtEnd;

			private float _003Cfrom_003E5__2;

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
			public _003COutfitFadeRoutine_003Ed__59(int _003C_003E1__state)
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
				//IL_001e: Expected I4, but got I8
				//IL_014d: Expected I4, but got I8
				//IL_0303: Expected I4, but got Obj
				//IL_01db: Expected F4, but got I4
				DanaController danaController = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					SpriteRenderer[] array = renderers;
					_003C_003E1__state = -1;
					if (array.Length != 0)
					{
						if (array.Length > 0)
						{
							if (!(array[0] != null))
							{
								goto IL_0101;
							}
							SpriteRenderer[] array2 = renderers;
							if (array2.Length > 0)
							{
								_003Cfrom_003E5__2 = array2[0].color.a;
								_003Ct_003E5__3 = 0f;
								goto IL_0303;
							}
						}
						IndexOutOfRangeException ex = new IndexOutOfRangeException();
						return (byte)(int)ex != 0;
					}
					goto IL_0101;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_02c3;
				}
				_003C_003E1__state = -1;
				goto IL_0303;
				IL_0303:
				if (0.25f > _003Ct_003E5__3)
				{
					float deltaTime = Time.deltaTime;
					float num = (_003Ct_003E5__3 = deltaTime + _003Ct_003E5__3) * 4f;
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
					float num2 = to - _003Cfrom_003E5__2;
					float num3 = num2 * num;
					float a = num3 + _003Cfrom_003E5__2;
					_003C_003E4__this.SetOutfitFadeAlpha(renderers, a);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_003C_003E4__this.SetOutfitFadeAlpha(renderers, to);
				bool flag = ((Dictionary<object, object>)(object)danaController.outfitFadeRoutines).Remove((object)go);
				if (deactivateAtEnd)
				{
					go.SetActive(value: false);
					_003C_003E4__this.SetOutfitFadeAlpha(renderers, 1f);
				}
				goto IL_02c3;
				IL_02c3:
				return false;
				IL_0101:
				_003Cfrom_003E5__2 = 1f;
				_003Ct_003E5__3 = 0f;
				goto IL_0303;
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
		private sealed class _003CTemporaryExpressionCoroutine_003Ed__44 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaController _003C_003E4__this;

			public ExpressionTokens tokens;

			public float duration;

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
			public _003CTemporaryExpressionCoroutine_003Ed__44(int _003C_003E1__state)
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
				//IL_00b6: Expected I4, but got I8
				//IL_0178: Expected I4, but got Obj
				//IL_0050: Expected VT, but got Ref
				//IL_0122: Expected Obj, but got Ref
				//IL_012f: Invalid comparison between VT and I4
				//IL_015f: Expected VT, but got Ref
				DanaController danaController = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						danaController.IsTemporaryExpressionActive = true;
						object obj = default;
						_003C_003E4__this.ApplyTokens((ExpressionTokens)(&obj));
						WaitForSeconds waitForSeconds = new WaitForSeconds(duration);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 1;
						return true;
					}
					goto IL_016a;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						goto IL_016a;
					}
					danaController.IsTemporaryExpressionActive = false;
					danaController.temporaryExpressionCoroutine = null;
					GameStateManager gameStateManager = GameStateManager.Instance;
					if ((object)GameStateManager.Instance != null && gameStateManager.State != null)
					{
						object obj2 = default;
						ExpressionTokens? expressionTokens = ExpressionResolver.ResolveCurrent((GameState)(&obj2));
						if ((ExpressionTokens)expressionTokens != (ExpressionTokens)(object)0)
						{
							ExpressionTokens? expressionTokens2 = default;
							ExpressionTokens value = expressionTokens2.Value;
							_003C_003E4__this.ApplyTokens((ExpressionTokens)(&obj2));
						}
					}
				}
				return false;
				IL_016a:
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

		private BlinkLoop blinkLoop;

		private bool autoBlinkEnabled;

		private string autoBlinkName = "Close";

		private float autoMinInterval = 3f;

		private float autoMaxInterval = 5f;

		private float autoBlinkDuration = 0.12f;

		private HashSet<string> autoBlinkSuppressOn;

		private List<string> poseNames;

		private Coroutine temporaryExpressionCoroutine;

		private ExpressionTokens currentTemporaryTokens;

		private const float PoseBouncePx = 8f;

		private const float PoseBounceDuration = 0.35f;

		private Tween poseBounceTween;

		private const float OutfitFadeDuration = 0.25f;

		private readonly Dictionary<GameObject, Coroutine> outfitFadeRoutines;

		public DanaPoseState State { get; private set; }

		public bool IsTemporaryExpressionActive { get; private set; }

		private void Awake()
		{
			CollectPoseNames();
		}

		private void CollectPoseNames()
		{
			List<string> list = poseNames;
			int size = list._size;
			int version = list._version + 1;
			list._version = version;
			list._size = 0;
			if (list._size > 0)
			{
				Array.Clear(list._items, 0, list._size);
				string text = null;
			}
			Transform transform = base.transform;
			int num = 0;
			int num2 = 0;
			int num3 = default;
			while (true)
			{
				int childCount = transform.childCount;
				List<object> list2 = (List<object>)(object)poseNames;
				if (num >= childCount)
				{
					break;
				}
				Transform transform2 = base.transform;
				Transform child = transform2.GetChild(num2);
				string text2 = child.name;
				int version2 = list2._version + 1;
				list2._version = version2;
				object[] items = list2._items;
				if (list2._size >= items.Length)
				{
					list2.AddWithResize((object)text2);
					size = 0;
				}
				else
				{
					int size2 = list2._size + 1;
					list2._size = size2;
					items[num3] = text2;
					size = 0;
				}
				num2++;
				transform = base.transform;
				num = num2;
				string text = text2;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			string arg = string.Join(", ", poseNames);
			object arg2 = default;
			string message = $"[DanaController] {arg2}個のポーズ登録: {arg}";
			Debug.Log(message);
		}

		public List<string> GetPoseNames()
		{
			return (List<string>)(object)new List<object>(poseNames);
		}

		public void SetPose(string poseName)
		{
			if (blinkLoop != null)
			{
				blinkLoop.Stop();
			}
			Transform parent = transform;
			GameObject gameObject = GameObjectUtils.FindDirectChild(parent, poseName);
			if (gameObject != null)
			{
				Transform parent2 = transform;
				GameObjectUtils.ActivateOnlyChild(parent2, poseName);
				DanaPoseState danaPoseState = AnalyzePose(poseName, gameObject);
				State = danaPoseState;
				if (State != null)
				{
					DanaPoseState danaPoseState2 = State;
					if (danaPoseState2.armSlot != null)
					{
						danaPoseState2.armSlot.DetectCurrent();
					}
					DanaPoseState danaPoseState3 = State;
					if (danaPoseState3.outfitSlot != null)
					{
						danaPoseState3.outfitSlot.DetectCurrent();
					}
					DanaPoseState danaPoseState4 = State;
					if (danaPoseState4.headSlot != null)
					{
						danaPoseState4.headSlot.DetectCurrent();
						AnalyzeCurrentHead();
					}
				}
				ApplyAutoBlinking();
			}
			else
			{
				string message = "[DanaController] Pose '" + poseName + "' not found";
				Debug.LogWarning(message);
			}
		}

		private DanaPoseState AnalyzePose(string poseName, GameObject poseRoot)
		{
			DanaPoseState danaPoseState = new DanaPoseState();
			if (danaPoseState != null)
			{
				danaPoseState.poseName = poseName;
				danaPoseState.poseRoot = poseRoot;
				if ((object)poseRoot != null)
				{
					Transform parent = poseRoot.transform;
					GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(parent, "Arm");
					if (!(gameObject != null))
					{
						goto IL_0167;
					}
					if ((object)gameObject != null)
					{
						Transform transform = gameObject.transform;
						if ((object)transform != null)
						{
							if (transform.childCount != 0)
							{
								danaPoseState.armIsSingle = false;
								Transform parent2 = gameObject.transform;
								SingleSlot armSlot = new SingleSlot(parent2);
								danaPoseState.armSlot = armSlot;
							}
							else
							{
								danaPoseState.armIsSingle = true;
								danaPoseState.armSingle = gameObject;
							}
							goto IL_0167;
						}
					}
				}
			}
			goto IL_0490;
			IL_0167:
			Transform parent3 = poseRoot.transform;
			GameObject gameObject2 = GameObjectUtils.FindDirectChildStartsWith(parent3, "Sperm_on_dress");
			if (gameObject2 != null)
			{
				if ((object)gameObject2 == null)
				{
					goto IL_0490;
				}
				Transform parent4 = gameObject2.transform;
				MultiToggle spermOnDress = new MultiToggle(parent4);
				danaPoseState.spermOnDress = spermOnDress;
			}
			Transform parent5 = poseRoot.transform;
			GameObject gameObject3 = GameObjectUtils.FindDirectChildStartsWith(parent5, "Outfit");
			if (gameObject3 != null)
			{
				if ((object)gameObject3 == null)
				{
					goto IL_0490;
				}
				Transform parent6 = gameObject3.transform;
				GameObject gameObject4 = GameObjectUtils.FindDirectChildStartsWith(parent6, "Outfit1");
				if (gameObject4 != null)
				{
					if ((object)gameObject4 == null)
					{
						goto IL_0490;
					}
					Transform parent7 = gameObject4.transform;
					SingleSlot outfitSlot = new SingleSlot(parent7, allowEmpty: true);
					danaPoseState.outfitSlot = outfitSlot;
				}
			}
			Transform parent8 = poseRoot.transform;
			GameObject gameObject5 = GameObjectUtils.FindDirectChildStartsWith(parent8, "Attachments");
			if (gameObject5 != null)
			{
				if ((object)gameObject5 == null)
				{
					goto IL_0490;
				}
				Transform parent9 = gameObject5.transform;
				MultiToggle attachments = new MultiToggle(parent9);
				danaPoseState.attachments = attachments;
			}
			Transform parent10 = poseRoot.transform;
			GameObject body = GameObjectUtils.FindDirectChildStartsWith(parent10, "Body");
			danaPoseState.body = body;
			Transform parent11 = poseRoot.transform;
			GameObject gameObject6 = GameObjectUtils.FindDirectChildStartsWith(parent11, "Head");
			if (gameObject6 != null)
			{
				if ((object)gameObject6 == null)
				{
					goto IL_0490;
				}
				Transform parent12 = gameObject6.transform;
				SingleSlot headSlot = new SingleSlot(parent12);
				danaPoseState.headSlot = headSlot;
			}
			return danaPoseState;
			IL_0490:
			return (DanaPoseState)(object)new NullReferenceException();
		}

		private void DetectCurrentSlotStates()
		{
			if (State != null)
			{
				DanaPoseState danaPoseState = State;
				if (danaPoseState.armSlot != null)
				{
					danaPoseState.armSlot.DetectCurrent();
				}
				DanaPoseState danaPoseState2 = State;
				if (danaPoseState2.outfitSlot != null)
				{
					danaPoseState2.outfitSlot.DetectCurrent();
				}
				DanaPoseState danaPoseState3 = State;
				if (danaPoseState3.headSlot != null)
				{
					danaPoseState3.headSlot.DetectCurrent();
					AnalyzeCurrentHead();
				}
			}
		}

		private void AnalyzeCurrentHead()
		{
			DanaPoseState danaPoseState = State;
			danaPoseState.eyebrowSlot = null;
			DanaPoseState danaPoseState2 = State;
			danaPoseState2.eyeSlot = null;
			DanaPoseState danaPoseState3 = State;
			danaPoseState3.mouthSlot = null;
			DanaPoseState danaPoseState4 = State;
			danaPoseState4.blushSlot = null;
			DanaPoseState danaPoseState5 = State;
			if (danaPoseState5.headSlot == null)
			{
				return;
			}
			SingleSlot headSlot = danaPoseState5.headSlot;
			if (string.IsNullOrEmpty(headSlot.CurrentName))
			{
				return;
			}
			DanaPoseState danaPoseState6 = State;
			SingleSlot headSlot2 = danaPoseState6.headSlot;
			GameObject gameObject = GameObjectUtils.FindDirectChildStartsWith(headSlot2.parent, headSlot2.CurrentName);
			if (!(gameObject != null))
			{
				return;
			}
			Transform parent = gameObject.transform;
			GameObject gameObject2 = GameObjectUtils.FindDirectChildStartsWith(parent, "Face");
			if (!(gameObject2 != null))
			{
				Transform parent2 = gameObject.transform;
				GameObject gameObject3 = GameObjectUtils.FindDirectChildStartsWith(parent2, "Blush");
				if (!(gameObject3 != null))
				{
					return;
				}
				DanaPoseState danaPoseState7 = State;
				Transform parent3 = gameObject3.transform;
				SingleSlot blushSlot = new SingleSlot(parent3, allowEmpty: true);
				danaPoseState7.blushSlot = blushSlot;
			}
			else
			{
				Transform parent4 = gameObject2.transform;
				GameObject gameObject4 = GameObjectUtils.FindDirectChildStartsWith(parent4, "Eyebrow");
				Transform parent5 = gameObject2.transform;
				GameObject gameObject5 = GameObjectUtils.FindDirectChildStartsWith(parent5, "Eye");
				Transform parent6 = gameObject2.transform;
				GameObject gameObject6 = GameObjectUtils.FindDirectChildStartsWith(parent6, "Mouth");
				Transform parent7 = gameObject2.transform;
				GameObject gameObject7 = GameObjectUtils.FindDirectChildStartsWith(parent7, "Blush");
				if (gameObject4 != null)
				{
					DanaPoseState danaPoseState8 = State;
					Transform parent8 = gameObject4.transform;
					SingleSlot eyebrowSlot = new SingleSlot(parent8);
					danaPoseState8.eyebrowSlot = eyebrowSlot;
					DanaPoseState danaPoseState9 = State;
					danaPoseState9.eyebrowSlot.DetectCurrent();
				}
				if (gameObject5 != null)
				{
					DanaPoseState danaPoseState10 = State;
					Transform parent9 = gameObject5.transform;
					SingleSlot eyeSlot = new SingleSlot(parent9);
					danaPoseState10.eyeSlot = eyeSlot;
					DanaPoseState danaPoseState11 = State;
					danaPoseState11.eyeSlot.DetectCurrent();
				}
				if (gameObject6 != null)
				{
					DanaPoseState danaPoseState12 = State;
					Transform parent10 = gameObject6.transform;
					SingleSlot mouthSlot = new SingleSlot(parent10);
					danaPoseState12.mouthSlot = mouthSlot;
					DanaPoseState danaPoseState13 = State;
					danaPoseState13.mouthSlot.DetectCurrent();
				}
				if (!(gameObject7 != null))
				{
					return;
				}
				DanaPoseState danaPoseState14 = State;
				Transform parent11 = gameObject7.transform;
				SingleSlot singleSlot = new SingleSlot(parent11, allowEmpty: true);
				SingleSlot blushSlot2 = singleSlot.WithExclude("D");
				danaPoseState14.blushSlot = blushSlot2;
			}
			DanaPoseState danaPoseState15 = State;
			danaPoseState15.blushSlot.DetectCurrent();
		}

		public void EnableAutoBlinking(string blinkName = "Close", float minInterval = 3f, float maxInterval = 5f, float blinkDuration = 0.12f, params string[] suppressOn)
		{
			//IL_0036: Expected Obj, but got I4
			//IL_0052: Expected Obj, but got I
			//IL_005f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0064: Expected Obj, but got Unknown
			autoBlinkEnabled = true;
			autoBlinkName = blinkName;
			autoMinInterval = minInterval;
			autoMaxInterval = maxInterval;
			float num = default;
			autoBlinkDuration = num;
			autoBlinkSuppressOn.Clear();
			object obj = default;
			if (obj != null)
			{
				object obj2 = 0;
				while (true)
				{
					object obj3 = obj2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ stack_30+18]");
					if ((nint)obj3 >= 0)
					{
						break;
					}
					HashSet<string> hashSet = autoBlinkSuppressOn;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v94 @ stack_30+20+v72 @ rbx_v7*8]");
					bool flag = hashSet.Add((string)0);
					obj2++;
				}
			}
			ApplyAutoBlinking();
		}

		public void DisableAutoBlinking()
		{
			autoBlinkEnabled = false;
			if (blinkLoop != null)
			{
				blinkLoop.Stop();
			}
		}

		private unsafe void ApplyAutoBlinking()
		{
			//IL_00e9: Expected Obj, but got Ref
			//IL_0116: Expected VT, but got Ref
			if (!autoBlinkEnabled)
			{
				return;
			}
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.eyeSlot != null)
			{
				SingleSlot eyeSlot = danaPoseState.eyeSlot;
				if (!string.IsNullOrEmpty(eyeSlot.CurrentName))
				{
					if (this.blinkLoop == null)
					{
						BlinkLoop blinkLoop = new BlinkLoop(this);
						this.blinkLoop = blinkLoop;
					}
					BlinkLoop blinkLoop2 = this.blinkLoop;
					blinkLoop2.SuppressOn.Clear();
					HashSet<object>.Enumerator enumerator2 = default;
					HashSet<object>.Enumerator enumerator = ((HashSet<object>)(&enumerator2)).GetEnumerator();
					HashSet<object>.Enumerator enumerator3 = default;
					string item = default;
					float minInterval = default;
					float maxInterval = default;
					float blinkDuration = default;
					while (true)
					{
						if (enumerator3.MoveNext())
						{
							BlinkLoop blinkLoop3 = this.blinkLoop;
							bool flag = this.blinkLoop == null;
							HashSet<object>.Enumerator enumerator4 = (HashSet<object>.Enumerator)(&enumerator3);
							if (flag)
							{
								break;
							}
							bool flag2 = blinkLoop3.SuppressOn.Add(item);
							continue;
						}
						((HashSet<string>.Enumerator*)(&enumerator3))->Dispose();
						DanaPoseState danaPoseState2 = State;
						SingleSlot eyeSlot2 = danaPoseState2.eyeSlot;
						this.blinkLoop.Start(danaPoseState2.eyeSlot, eyeSlot2.CurrentName, autoBlinkName, minInterval, maxInterval, blinkDuration);
						return;
					}
					throw new NullReferenceException();
				}
			}
			if (this.blinkLoop != null)
			{
				this.blinkLoop.Stop();
			}
		}

		public void SetArm(string name)
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.armSlot != null)
			{
				danaPoseState.armSlot.Set(name);
			}
			else
			{
				Debug.LogWarning("[DanaController] No Arms slot for current pose.(single image)");
			}
		}

		public void SetOutfit(string name)
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.outfitSlot != null)
			{
				danaPoseState.outfitSlot.Set(name);
			}
		}

		public void ToggleSperm(string name, bool active)
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.spermOnDress != null)
			{
				danaPoseState.spermOnDress.Set(name, active);
			}
		}

		public void ToggleAttachment(string name, bool active)
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.attachments != null)
			{
				danaPoseState.attachments.Set(name, active);
			}
		}

		public void SetHead(string name)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AAA]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			DanaPoseState danaPoseState = State;
			if (State == null || danaPoseState.headSlot == null)
			{
				return;
			}
			bool flag = string.IsNullOrEmpty(name);
			string text = name;
			if (!flag)
			{
				bool flag2 = HeadSlotHas(name);
				text = name;
				if (!flag2)
				{
					text = "Head3";
				}
			}
			DanaPoseState danaPoseState2 = State;
			SingleSlot headSlot = danaPoseState2.headSlot;
			if (blinkLoop != null && blinkLoop.IsRunning)
			{
				DanaPoseState danaPoseState3 = State;
				if (danaPoseState3.eyeSlot != null)
				{
					blinkLoop.StopAndRestoreNormal(danaPoseState3.eyeSlot);
					goto IL_017c;
				}
			}
			if (blinkLoop != null)
			{
				blinkLoop.Stop();
			}
			goto IL_017c;
			IL_017c:
			DanaPoseState danaPoseState4 = State;
			danaPoseState4.headSlot.Set(text);
			AnalyzeCurrentHead();
			if (!string.IsNullOrEmpty(headSlot.CurrentName))
			{
				DanaPoseState danaPoseState5 = State;
				SingleSlot headSlot2 = danaPoseState5.headSlot;
				if (headSlot.CurrentName != headSlot2.CurrentName)
				{
					GameStateManager gameStateManager = GameStateManager.Instance;
					if ((object)GameStateManager.Instance != null)
					{
						GameState gameState = gameStateManager.State;
						if (gameStateManager.State != null)
						{
							DanaPoseState danaPoseState6 = State;
							if (danaPoseState6.blushSlot != null)
							{
								if (!gameState.isAfterOrgasm)
								{
									ApplyBlushForCurrentOrgasm(gameState.orgasm);
								}
								else if (danaPoseState6 != null && danaPoseState6.blushSlot != null)
								{
									danaPoseState6.blushSlot.Set("2");
								}
							}
						}
					}
				}
			}
			ApplyAutoBlinking();
		}

		private unsafe bool HeadSlotHas(string name)
		{
			//IL_00eb: Expected I4, but got Obj
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.headSlot != null)
			{
				List<string> allNames = danaPoseState.headSlot.GetAllNames();
				if (allNames == null)
				{
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				string actual = default;
				while (enumerator.MoveNext())
				{
					if (SingleSlot.NameMatches(actual, name))
					{
						((List<string>.Enumerator*)(&enumerator))->Dispose();
						return true;
					}
				}
				((List<string>.Enumerator*)(&enumerator))->Dispose();
			}
			return false;
		}

		public bool HasHead(string name)
		{
			return HeadSlotHas(name);
		}

		public void SetEyebrow(string name)
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.eyebrowSlot != null)
			{
				danaPoseState.eyebrowSlot.Set(name);
			}
		}

		public void SetEye(string name)
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.eyeSlot != null)
			{
				danaPoseState.eyeSlot.Set(name);
			}
			if (this.blinkLoop != null && this.blinkLoop.IsRunning)
			{
				BlinkLoop blinkLoop = this.blinkLoop;
				blinkLoop.NormalName = name;
			}
		}

		public void SetMouth(string name)
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.mouthSlot != null)
			{
				danaPoseState.mouthSlot.Set(name);
			}
		}

		public void SetBlush(string name)
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.blushSlot != null)
			{
				danaPoseState.blushSlot.Set(name);
			}
		}

		public void ClearBlush()
		{
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.blushSlot != null)
			{
				danaPoseState.blushSlot.Clear();
			}
		}

		public void SetD(bool active)
		{
			DanaPoseState danaPoseState = State;
			UnityEngine.Object obj;
			if (State != null)
			{
				SingleSlot blushSlot = danaPoseState.blushSlot;
				if (danaPoseState.blushSlot != null)
				{
					obj = blushSlot.parent;
					goto IL_0050;
				}
			}
			obj = null;
			goto IL_0050;
			IL_0050:
			if (!(obj != null))
			{
				return;
			}
			DanaPoseState danaPoseState2 = State;
			SingleSlot blushSlot2 = danaPoseState2.blushSlot;
			int num = 0;
			int num2 = 0;
			while (true)
			{
				int childCount = blushSlot2.parent.childCount;
				if (num2 < childCount)
				{
					Transform child = blushSlot2.parent.GetChild(num);
					string actual = child.name;
					if (!SingleSlot.NameMatches(actual, "D"))
					{
						num++;
						num2 = num;
						continue;
					}
					GameObject gameObject = child.gameObject;
					gameObject.SetActive(active);
					break;
				}
				break;
			}
		}

		public void ApplyTokens(ExpressionTokens tokens)
		{
			if (!string.IsNullOrEmpty(tokens.head))
			{
				SetHead(tokens.head);
			}
			if (!string.IsNullOrEmpty(tokens.eyebrow))
			{
				DanaPoseState danaPoseState = State;
				if (State != null && danaPoseState.eyebrowSlot != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm2,8\"");
					danaPoseState.eyebrowSlot.Set(tokens.head);
				}
			}
			if (!string.IsNullOrEmpty(tokens.eye))
			{
				SetEye(tokens.eye);
			}
			if (!string.IsNullOrEmpty(tokens.mouth))
			{
				DanaPoseState danaPoseState2 = State;
				if (State != null && danaPoseState2.mouthSlot != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm1,8\"");
					danaPoseState2.mouthSlot.Set(tokens.eye);
				}
			}
			if (!string.IsNullOrEmpty(tokens.blush))
			{
				DanaPoseState danaPoseState3 = State;
				if (State != null && danaPoseState3.blushSlot != null)
				{
					danaPoseState3.blushSlot.Set(tokens.blush);
				}
			}
			bool flag = string.IsNullOrEmpty(tokens.despise);
			bool d = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
			SetD(d);
		}

		public void SetTemporaryExpression(ExpressionTokens tokens, float duration)
		{
			//IL_00be: Expected VT, but got Obj
			//IL_00e9: Expected VT, but got Obj
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				if (gameStateManager.State != null && (gameState.isAfterOrgasm || gameState.vibeMeltdown))
				{
					return;
				}
			}
			if (temporaryExpressionCoroutine != null)
			{
				StopCoroutine(temporaryExpressionCoroutine);
			}
			currentTemporaryTokens = (ExpressionTokens)tokens.head;
			_ = tokens.eye;
			_ = tokens.blush;
			_003CTemporaryExpressionCoroutine_003Ed__44 obj = new _003CTemporaryExpressionCoroutine_003Ed__44(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.tokens = (ExpressionTokens)tokens.head;
			_ = tokens.eye;
			_ = tokens.blush;
			obj.duration = duration;
			Coroutine coroutine = StartCoroutine(obj);
			temporaryExpressionCoroutine = coroutine;
		}

		public void ClearTemporaryExpression()
		{
			if (temporaryExpressionCoroutine != null)
			{
				StopCoroutine(temporaryExpressionCoroutine);
				temporaryExpressionCoroutine = null;
			}
			IsTemporaryExpressionActive = false;
			ApplyResolvedExpression();
		}

		[IteratorStateMachine(typeof(_003CTemporaryExpressionCoroutine_003Ed__44))]
		private IEnumerator TemporaryExpressionCoroutine(ExpressionTokens tokens, float duration)
		{
			//IL_0017: Expected VT, but got Obj
			_003CTemporaryExpressionCoroutine_003Ed__44 obj = new _003CTemporaryExpressionCoroutine_003Ed__44(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.tokens = (ExpressionTokens)tokens.head;
			_ = tokens.eye;
			_ = tokens.blush;
			obj.duration = duration;
			return obj;
		}

		public unsafe void ApplyResolvedExpression()
		{
			//IL_0047: Expected Obj, but got Ref
			//IL_0054: Invalid comparison between VT and I4
			//IL_007f: Expected VT, but got Ref
			if (IsTemporaryExpressionActive)
			{
				return;
			}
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
			object obj = default;
			ExpressionTokens? expressionTokens = ExpressionResolver.ResolveCurrent((GameState)(&obj));
			if ((ExpressionTokens)expressionTokens != (ExpressionTokens)(object)0)
			{
				ExpressionTokens? expressionTokens2 = default;
				ExpressionTokens value = expressionTokens2.Value;
				ApplyTokens((ExpressionTokens)(&obj));
			}
			if (!gameState.isAfterOrgasm)
			{
				ApplyBlushForCurrentOrgasm(gameState.orgasm);
				return;
			}
			DanaPoseState danaPoseState = State;
			if (State != null && danaPoseState.blushSlot != null)
			{
				danaPoseState.blushSlot.Set("2");
			}
		}

		private void ApplyBlushForCurrentOrgasm(float orgasm)
		{
			DanaPoseState danaPoseState = State;
			if (State == null || danaPoseState.blushSlot == null)
			{
				return;
			}
			if (!(30f < orgasm))
			{
				DanaPoseState danaPoseState2 = State;
				if (State != null && danaPoseState2.blushSlot != null)
				{
					danaPoseState2.blushSlot.Clear();
				}
				return;
			}
			string text = ((!(55f < orgasm)) ? 1 : ((!(85f < orgasm)) ? 2 : 3)).ToString();
			DanaPoseState danaPoseState3 = State;
			if (State != null && danaPoseState3.blushSlot != null)
			{
				danaPoseState3.blushSlot.Set(text);
			}
		}

		public unsafe void SetPoseClean(string poseName)
		{
			//IL_0280: Expected VT, but got Ref
			SetPose(poseName);
			if (State == null)
			{
				return;
			}
			DanaPoseState danaPoseState = State;
			if (danaPoseState.attachments != null)
			{
				danaPoseState.attachments.SetAll(active: false);
			}
			DanaPoseState danaPoseState2 = State;
			if (danaPoseState2.spermOnDress != null)
			{
				danaPoseState2.spermOnDress.SetAll(active: false);
			}
			DanaPoseState danaPoseState3 = State;
			string text;
			if (danaPoseState3.headSlot != null)
			{
				List<string> allNames = danaPoseState3.headSlot.GetAllNames();
				text = FindFirstMatch(allNames, "Head1");
				if (text == null)
				{
					text = FindFirstMatch(allNames, "Head2");
					if (text == null)
					{
						text = FindFirstMatch(allNames, "Head3");
						if (text == null)
						{
							if (allNames._size > (nint)text)
							{
								text = allNames[0];
								if (text != null)
								{
									goto IL_01c3;
								}
							}
							goto IL_01d2;
						}
					}
				}
				goto IL_01c3;
			}
			goto IL_01d2;
			IL_01c3:
			SetHead(text);
			goto IL_01d2;
			IL_01d2:
			DanaPoseState danaPoseState4 = State;
			if (danaPoseState4.blushSlot != null)
			{
				danaPoseState4.blushSlot.Clear();
				SetD(active: false);
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null && gameStateManager.State != null)
			{
				if (!IsTemporaryExpressionActive)
				{
					ApplyResolvedExpression();
				}
				else
				{
					object obj = default;
					ApplyTokens((ExpressionTokens)(&obj));
				}
				return;
			}
			DanaPoseState danaPoseState5 = State;
			if (danaPoseState5.eyebrowSlot != null)
			{
				danaPoseState5.eyebrowSlot.Set("1");
			}
			DanaPoseState danaPoseState6 = State;
			if (danaPoseState6.eyeSlot != null)
			{
				SetEye("1-1");
			}
			DanaPoseState danaPoseState7 = State;
			if (danaPoseState7.mouthSlot == null)
			{
				return;
			}
			List<string> allNames2 = danaPoseState7.mouthSlot.GetAllNames();
			string text2 = FindFirstMatch(allNames2, "1a");
			bool flag = text2 != null;
			string text3 = text2;
			if (!flag)
			{
				string text4 = FindFirstMatch(allNames2, "1");
				bool flag2 = text4 == null;
				text3 = text4;
				if (flag2)
				{
					return;
				}
			}
			DanaPoseState danaPoseState8 = State;
			if (State != null && danaPoseState8.mouthSlot != null)
			{
				danaPoseState8.mouthSlot.Set(text3);
			}
		}

		private unsafe static string FindFirstMatch(List<string> names, string target)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			string actual = default;
			while (enumerator.MoveNext())
			{
				if (SingleSlot.NameMatches(actual, target))
				{
					((List<string>.Enumerator*)(&enumerator))->Dispose();
					return target;
				}
			}
			((List<string>.Enumerator*)(&enumerator))->Dispose();
			return null;
		}

		public unsafe void PlayPoseBounceEffect()
		{
			//IL_005d: Expected VT, but got Ref
			if (poseBounceTween != null)
			{
				poseBounceTween.Kill(complete: true);
			}
			Transform target = transform;
			object obj = default;
			float elasticity = default;
			bool snapping = default;
			Tweener tweener = target.DOPunchPosition((Vector3)(&obj), 0.35f, 2, elasticity, snapping);
			poseBounceTween = tweener;
		}

		public unsafe void SetOutfitFaded(string name)
		{
			//IL_017f: Expected Obj, but got I4
			//IL_0278: Expected VT, but got Ref
			//IL_024c: Expected Obj, but got I4
			DanaPoseState danaPoseState = State;
			if (State != null)
			{
				SingleSlot outfitSlot = danaPoseState.outfitSlot;
				if (danaPoseState.outfitSlot != null && outfitSlot.parent != null)
				{
					List<GameObject> list = new List<GameObject>();
					int num = 0;
					int num2 = 0;
					while (true)
					{
						int childCount = outfitSlot.parent.childCount;
						if (num >= childCount)
						{
							break;
						}
						Transform child = outfitSlot.parent.GetChild(num2);
						GameObject gameObject = child.gameObject;
						if (gameObject.activeSelf)
						{
							list.Add(gameObject);
						}
						num2++;
						num = num2;
					}
					if (!string.IsNullOrEmpty(name))
					{
						danaPoseState.outfitSlot.Set(name);
					}
					else
					{
						danaPoseState.outfitSlot.Clear();
					}
					object obj = 0;
					int num3 = 0;
					int num4 = 0;
					while (true)
					{
						int childCount2 = outfitSlot.parent.childCount;
						if (num4 >= childCount2)
						{
							break;
						}
						Transform child2 = outfitSlot.parent.GetChild(num3);
						GameObject gameObject2 = child2.gameObject;
						if (gameObject2.activeSelf && !((List<object>)(object)list).Contains((object)gameObject2))
						{
							BeginOutfitFadeIn(gameObject2);
							obj = 1;
						}
						num3++;
						num4 = num3;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					List<object>.Enumerator enumerator = default;
					GameObject gameObject3 = default;
					while (true)
					{
						if (enumerator.MoveNext())
						{
							bool flag = (object)gameObject3 == null;
							List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
							if (flag)
							{
								break;
							}
							if (!gameObject3.activeSelf)
							{
								gameObject3.SetActive(value: true);
								if (string.IsNullOrEmpty(name) || obj != null)
								{
									BeginOutfitFadeOutThenDeactivate(gameObject3);
								}
							}
							continue;
						}
						((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
						return;
					}
					throw new NullReferenceException();
				}
			}
			bool flag2 = string.IsNullOrEmpty(name);
			DanaPoseState danaPoseState2 = State;
			if (!flag2)
			{
				if (State != null && danaPoseState2.outfitSlot != null)
				{
					danaPoseState2.outfitSlot.Set(name);
				}
			}
			else if (State != null && danaPoseState2.outfitSlot != null)
			{
				danaPoseState2.outfitSlot.Clear();
			}
		}

		private void BeginOutfitFadeIn(GameObject go)
		{
			if (go != null)
			{
				CancelOutfitFade(go);
				SpriteRenderer[] componentsInChildren = go.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
				SetOutfitFadeAlpha(componentsInChildren, 0f);
				bool deactivateAtEnd = default;
				IEnumerator routine = OutfitFadeRoutine(go, componentsInChildren, 1f, deactivateAtEnd);
				Coroutine value = StartCoroutine(routine);
				((Dictionary<object, object>)(object)outfitFadeRoutines)[(object)go] = value;
			}
		}

		private void BeginOutfitFadeOutThenDeactivate(GameObject go)
		{
			if (go != null)
			{
				CancelOutfitFade(go);
				SpriteRenderer[] componentsInChildren = go.GetComponentsInChildren<SpriteRenderer>(includeInactive: true);
				bool deactivateAtEnd = default;
				IEnumerator routine = OutfitFadeRoutine(go, componentsInChildren, 0f, deactivateAtEnd);
				Coroutine value = StartCoroutine(routine);
				((Dictionary<object, object>)(object)outfitFadeRoutines)[(object)go] = value;
			}
		}

		private void CancelOutfitFade(GameObject go)
		{
			if (((Dictionary<object, object>)(object)outfitFadeRoutines).TryGetValue((object)go, out object value))
			{
				if (value != null)
				{
					StopCoroutine((Coroutine)value);
				}
				bool flag = ((Dictionary<object, object>)(object)outfitFadeRoutines).Remove((object)go);
			}
		}

		[IteratorStateMachine(typeof(_003COutfitFadeRoutine_003Ed__59))]
		private IEnumerator OutfitFadeRoutine(GameObject go, SpriteRenderer[] renderers, float to, bool deactivateAtEnd)
		{
			_003COutfitFadeRoutine_003Ed__59 obj = new _003COutfitFadeRoutine_003Ed__59(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.go = go;
			obj.renderers = renderers;
			bool deactivateAtEnd2 = default;
			obj.deactivateAtEnd = deactivateAtEnd2;
			obj.to = to;
			return obj;
		}

		private unsafe void SetOutfitFadeAlpha(SpriteRenderer[] renderers, float a)
		{
			//IL_00a6: Expected Obj, but got I4
			//IL_00af: Expected Obj, but got I4
			//IL_007c: Expected VT, but got Ref
			//IL_008a: Unknown result type (might be due to invalid IL or missing references)
			//IL_008f: Expected Obj, but got Unknown
			object obj = 0;
			object obj2 = 0;
			float num = default;
			while ((nint)obj2 < renderers.Length)
			{
				if (renderers[obj] != null)
				{
					Color color = renderers[obj].color;
					renderers[obj].color = (Color)(&num);
				}
				obj++;
				obj2 = obj;
			}
		}

		public unsafe void SetPoseKeepAttachments(string poseName)
		{
			//IL_01ed: Expected VT, but got Ref
			//IL_0490: Expected VT, but got Ref
			SetPose(poseName);
			if (State == null)
			{
				return;
			}
			DanaPoseState danaPoseState = State;
			string text;
			if (danaPoseState.headSlot != null)
			{
				List<string> allNames = danaPoseState.headSlot.GetAllNames();
				text = FindFirstMatch(allNames, "Head1");
				if (text == null)
				{
					text = FindFirstMatch(allNames, "Head2");
					if (text == null)
					{
						text = FindFirstMatch(allNames, "Head3");
						if (text == null)
						{
							if (allNames._size > (nint)text)
							{
								text = allNames[0];
								if (text != null)
								{
									goto IL_0131;
								}
							}
							goto IL_0140;
						}
					}
				}
				goto IL_0131;
			}
			goto IL_0140;
			IL_0131:
			SetHead(text);
			goto IL_0140;
			IL_0140:
			DanaPoseState danaPoseState2 = State;
			if (danaPoseState2.blushSlot != null)
			{
				danaPoseState2.blushSlot.Clear();
				SetD(active: false);
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance != null && gameStateManager.State != null)
			{
				if (!IsTemporaryExpressionActive)
				{
					ApplyResolvedExpression();
				}
				else
				{
					object obj = default;
					ApplyTokens((ExpressionTokens)(&obj));
				}
			}
			else
			{
				DanaPoseState danaPoseState3 = State;
				if (danaPoseState3.eyebrowSlot != null)
				{
					danaPoseState3.eyebrowSlot.Set("1");
				}
				DanaPoseState danaPoseState4 = State;
				if (danaPoseState4.eyeSlot != null)
				{
					SetEye("1-1");
				}
				DanaPoseState danaPoseState5 = State;
				if (danaPoseState5.mouthSlot != null)
				{
					List<string> allNames2 = danaPoseState5.mouthSlot.GetAllNames();
					string text2 = FindFirstMatch(allNames2, "1a");
					if (text2 == null)
					{
						text2 = FindFirstMatch(allNames2, "1");
						if (text2 == null)
						{
							goto IL_0387;
						}
					}
					DanaPoseState danaPoseState6 = State;
					if (State != null && danaPoseState6.mouthSlot != null)
					{
						danaPoseState6.mouthSlot.Set(text2);
					}
				}
			}
			goto IL_0387;
			IL_0387:
			DanaPoseState danaPoseState7 = State;
			if (danaPoseState7.attachments != null)
			{
				danaPoseState7.attachments.SetAll(active: false);
			}
			DanaPoseState danaPoseState8 = State;
			if (danaPoseState8.spermOnDress != null)
			{
				danaPoseState8.spermOnDress.SetAll(active: false);
			}
			ApplyAttachmentsFromGameState();
			if ((object)ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.PlayPoseChangeChair();
			}
			if (poseBounceTween != null)
			{
				poseBounceTween.Kill(complete: true);
			}
			Transform target = transform;
			object obj2 = default;
			float elasticity = default;
			bool snapping = default;
			Tweener tweener = target.DOPunchPosition((Vector3)(&obj2), 0.35f, 2, elasticity, snapping);
			poseBounceTween = tweener;
		}

		private void ApplyAttachmentsFromGameState()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6AB9]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null || State == null)
			{
				return;
			}
			DanaPoseState danaPoseState = State;
			if (danaPoseState.attachments != null)
			{
				if (gameState.dildoAttached)
				{
					bool flag = gameState.currentDanaPose == DanaPose.B2;
					string text = "Dildo0";
					if (!flag)
					{
						text = "Dildo";
					}
					danaPoseState.attachments.Set(text, active: true);
				}
				if (gameState.vibeAttached)
				{
					DanaPoseState danaPoseState2 = State;
					bool flag2 = gameState.currentDanaPose != DanaPose.B2;
					string text2 = "Vibe";
					if (!flag2)
					{
						text2 = "Vibe0";
					}
					danaPoseState2.attachments.Set(text2, active: true);
				}
				if (gameState.spermOnBack)
				{
					DanaPoseState danaPoseState3 = State;
					danaPoseState3.attachments.Set("Sperm_back", active: true);
				}
				if (gameState.spermOnAss)
				{
					DanaPoseState danaPoseState4 = State;
					danaPoseState4.attachments.Set("Sperm_ass", active: true);
				}
				if (gameState.spermInManko)
				{
					DanaPoseState danaPoseState5 = State;
					danaPoseState5.attachments.Set("Sperm_manko", active: true);
				}
				if (gameState.weltsLevel1)
				{
					DanaPoseState danaPoseState6 = State;
					danaPoseState6.attachments.Set("Welts1", active: true);
				}
				if (gameState.weltsLevel2)
				{
					DanaPoseState danaPoseState7 = State;
					danaPoseState7.attachments.Set("Welts2", active: true);
				}
				if (gameState.currentDanaPose == DanaPose.B2)
				{
					DanaPoseState danaPoseState8 = State;
					danaPoseState8.attachments.Set("Anal_big", active: true);
				}
			}
			DanaPoseState danaPoseState9 = State;
			if (danaPoseState9.spermOnDress != null && gameState.currentOutfit != OutfitState.Off)
			{
				if (gameState.spermOnBackOnDress)
				{
					danaPoseState9.spermOnDress.Set("Sperm_back", active: true);
				}
				if (gameState.spermOnAssOnDress)
				{
					DanaPoseState danaPoseState10 = State;
					danaPoseState10.spermOnDress.Set("Sperm_ass", active: true);
				}
			}
		}

		public DanaController()
		{
			HashSet<string> hashSet = (HashSet<string>)(object)new HashSet<object>();
			autoBlinkSuppressOn = hashSet;
			poseNames = new List<string>();
			outfitFadeRoutines = new Dictionary<GameObject, Coroutine>();
		}
	}
}

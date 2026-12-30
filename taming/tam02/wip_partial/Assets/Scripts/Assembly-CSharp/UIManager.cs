using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;

public class UIManager : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CAnimateNow_003Ed__50 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public UIManager _003C_003E4__this;

		private Image _003CnewPoseImage_003E5__2;

		private Vector2 _003CfaceOutPos_003E5__3;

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
		public _003CAnimateNow_003Ed__50(int _003C_003E1__state)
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
			//IL_03f1: Expected I4, but got I8
			//IL_0015: Expected Obj, but got I4
			//IL_01e2: Expected I4, but got I8
			//IL_002c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0031: Expected Obj, but got Unknown
			//IL_01ce: Expected I4, but got I8
			//IL_04e4: Expected Obj, but got I4
			//IL_0048: Unknown result type (might be due to invalid IL or missing references)
			//IL_004d: Expected Obj, but got Unknown
			//IL_0833: Expected I4, but got Obj
			//IL_01ba: Expected I4, but got I8
			//IL_0516: Expected F4, but got Obj
			//IL_035b: Expected VT, but got F4
			//IL_035b: Expected VT, but got Obj
			//IL_035b: Expected Obj, but got F4
			//IL_035b: Expected F4, but got Obj
			//IL_008a: Expected I4, but got I8
			//IL_068b: Expected Obj, but got I
			//IL_074e: Expected VT, but got I4
			//IL_076e: Expected native int or pointer, but got F4
			//IL_07c6: Expected VT, but got Obj
			//IL_07c6: Expected Obj, but got F4
			//IL_07c6: Expected F4, but got VT
			//IL_07c6: Expected F4, but got VT
			UIManager uIManager = _003C_003E4__this;
			bool flag = _003C_003E1__state == 0;
			Vector2 vector = default;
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
							if ((nint)obj3 == 1)
							{
								_003C_003E1__state = -1;
								if (uIManager.changeImage != null)
								{
									GameObject gameObject = uIManager.changeImage.gameObject;
									gameObject.SetActive(value: false);
								}
								uIManager.isAnimating = false;
								if (uIManager.nextButton != null)
								{
									bool interactable = !uIManager.lockedForSleep;
									uIManager.nextButton.interactable = interactable;
								}
								if (uIManager.bodyPoseController != null)
								{
									uIManager.bodyPoseController.ShowCurrentTargets(1f);
								}
							}
							return false;
						}
						_003C_003E1__state = -1;
						goto IL_0311;
					}
					_003C_003E1__state = -1;
				}
				else
				{
					_003C_003E1__state = -1;
					if (uIManager.pauseTime > 0f)
					{
						WaitForSeconds waitForSeconds = new WaitForSeconds(uIManager.pauseTime);
						_003C_003E2__current = waitForSeconds;
						_003C_003E1__state = 2;
						goto IL_0817;
					}
				}
				Vector2 anchoredPosition = uIManager.nowTransform.anchoredPosition;
				uIManager.nowTransform.anchoredPosition = vector;
				if (uIManager.bodyPoseController != null)
				{
					uIManager.bodyPoseController.SetPose(uIManager.currentPose);
				}
				if (uIManager.faceController != null)
				{
					uIManager.faceController.PlayForPose(uIManager.currentPose, isSub2_2: false);
					uIManager.faceController.ApplyPoseSlots(uIManager.currentPose);
				}
				if (!(uIManager.pauseTime > 0f))
				{
					goto IL_0311;
				}
				WaitForSeconds waitForSeconds2 = new WaitForSeconds(uIManager.pauseTime);
				_003C_003E2__current = waitForSeconds2;
				_003C_003E1__state = 3;
				goto IL_0817;
			}
			_003C_003E1__state = -1;
			uIManager.isAnimating = true;
			if (uIManager.nextButton != null)
			{
				uIManager.nextButton.interactable = false;
			}
			if (uIManager.currentPose == 2 && uIManager.finishButtonSprite != null)
			{
				uIManager.nextButtonImage.sprite = uIManager.finishButtonSprite;
			}
			Image[] poseImages = uIManager.poseImages;
			object obj4 = uIManager.currentPose - 1;
			Image poseImg = default;
			float poseFrom = default;
			float poseTo = default;
			Image changeImg = default;
			if ((nint)obj4 < poseImages.Length)
			{
				float num = (float)poseImages[obj4];
				int currentPose = uIManager.currentPose;
				Image[] poseImages2 = uIManager.poseImages;
				int currentPose2 = uIManager.currentPose + 1;
				uIManager.currentPose = currentPose2;
				if (uIManager.currentPose < poseImages2.Length)
				{
					_003CnewPoseImage_003E5__2 = poseImages2[currentPose];
					if (uIManager.actionOrderManager != null)
					{
						uIManager.actionOrderManager.ClearSelection();
					}
					if (ActionListPanel.Instance != null)
					{
						ActionListPanel.Instance.Hide();
					}
					if (uIManager.bodyPoseController != null)
					{
						uIManager.bodyPoseController.HideCurrentTargets();
					}
					Vector2 vector2 = uIManager.faceOriginalPos + uIManager.faceOffset;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UIManager)+F0]");
					nint num2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UIManager)+DC]");
					object obj5 = num2 + 0;
					_003CfaceOutPos_003E5__3 = vector2;
					if (uIManager.changeImage != null)
					{
						GameObject gameObject2 = uIManager.changeImage.gameObject;
						gameObject2.SetActive(value: true);
					}
					Vector2 faceTo;
					if (uIManager.changeImage != null)
					{
						Color color = uIManager.changeImage.color;
						faceTo = vector;
					}
					else
					{
						faceTo = (Vector2)0;
					}
					Color color2 = uIManager.nowImage.color;
					float value = ((float*)(nint)num)->m_value;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1389 @ r8_v17 (System.Single)+298] (should have been resolved before IL gen)");
					IEnumerator enumerator = uIManager.FadeStep(uIManager.nowImage, (float)vector, 0f, poseImg, poseFrom, poseTo, changeImg, num, (float)vector, (RectTransform)0.5f, (Vector2)uIManager.changeImage, faceTo);
					_003C_003E2__current = enumerator;
					_003C_003E1__state = 1;
					goto IL_0817;
				}
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (byte)(int)ex != 0;
			IL_0817:
			return true;
			IL_0311:
			IEnumerator enumerator2 = uIManager.FadeStep(uIManager.nowImage, 0f, 1f, poseImg, poseFrom, poseTo, changeImg, (float)_003CnewPoseImage_003E5__2, 0.5f, (RectTransform)1f, (Vector2)uIManager.changeImage, (Vector2)1f);
			_003C_003E2__current = enumerator2;
			_003C_003E1__state = 4;
			goto IL_0817;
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
	private sealed class _003CFadeStep_003Ed__55 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public Image nowImg;

		public Image poseImg;

		public Image changeImg;

		public UIManager _003C_003E4__this;

		public float nowFrom;

		public float nowTo;

		public float poseFrom;

		public float poseTo;

		public float changeFrom;

		public float changeTo;

		public RectTransform faceRect;

		public Vector2 faceFrom;

		public Vector2 faceTo;

		private float _003Ctimer_003E5__2;

		private Color _003CnowColor_003E5__3;

		private Color _003CposeColor_003E5__4;

		private Color _003CchangeColor_003E5__5;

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
		public _003CFadeStep_003Ed__55(int _003C_003E1__state)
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
			//IL_014b: Expected I4, but got I8
			//IL_056d: Expected I4, but got Obj
			//IL_005d: Expected VT, but got F4
			//IL_009a: Expected VT, but got F4
			//IL_0457: Expected VT, but got Ref
			//IL_0115: Expected VT, but got I4
			//IL_048d: Expected VT, but got Ref
			//IL_01fc: Expected F4, but got I4
			//IL_0105: Expected VT, but got F4
			//IL_0211: Expected VT, but got Ref
			//IL_0272: Expected F4, but got I4
			//IL_04f0: Expected VT, but got Ref
			//IL_0287: Expected VT, but got Ref
			//IL_0316: Expected F4, but got I4
			//IL_03c3: Expected F4, but got I4
			//IL_032a: Expected VT, but got Ref
			UIManager uIManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				_003Ctimer_003E5__2 = _003C_003E1__state;
				if ((object)nowImg != null)
				{
					_003CnowColor_003E5__3 = (Color)nowImg.color.r;
					if ((object)poseImg != null)
					{
						_003CposeColor_003E5__4 = (Color)poseImg.color.r;
						if (changeImg != null)
						{
							if ((object)changeImg == null)
							{
								goto IL_055f;
							}
							_003CchangeColor_003E5__5 = (Color)changeImg.color.r;
						}
						else
						{
							_003CchangeColor_003E5__5 = (Color)0;
						}
						goto IL_0599;
					}
				}
				goto IL_055f;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_0551;
			}
			_003C_003E1__state = -1;
			goto IL_0599;
			IL_0551:
			return false;
			IL_055f:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0599:
			Color color = default;
			Vector2 anchoredPosition = default;
			if (1f > _003Ctimer_003E5__2)
			{
				float deltaTime = Time.deltaTime;
				if ((object)_003C_003E4__this != null)
				{
					float num = deltaTime * uIManager.fadeSpeed;
					float num2 = (_003Ctimer_003E5__2 = num + _003Ctimer_003E5__2);
					if (!(0f > num2))
					{
						if (num2 > 1f)
						{
							num2 = 1f;
						}
					}
					else
					{
						num2 = 0f;
					}
					float num3 = nowTo - nowFrom;
					float num4 = num3 * num2;
					float num5 = num4 + nowFrom;
					if ((object)nowImg != null)
					{
						nowImg.color = (Color)(&color);
						float num6 = _003Ctimer_003E5__2;
						if (!(0f > _003Ctimer_003E5__2))
						{
							if (num6 > 1f)
							{
								num6 = 1f;
							}
						}
						else
						{
							num6 = 0f;
						}
						float num7 = poseTo - poseFrom;
						float num8 = num7 * num6;
						float num9 = num8 + poseFrom;
						if ((object)poseImg != null)
						{
							poseImg.color = (Color)(&color);
							if (changeImg != null)
							{
								float num10 = _003Ctimer_003E5__2;
								if (!(0f > _003Ctimer_003E5__2))
								{
									if (num10 > 1f)
									{
										num10 = 1f;
									}
								}
								else
								{
									num10 = 0f;
								}
								float num11 = changeTo - changeFrom;
								float num12 = num11 * num10;
								float num13 = num12 + changeFrom;
								if ((object)changeImg == null)
								{
									goto IL_055f;
								}
								changeImg.color = (Color)(&color);
							}
							if (faceRect != null)
							{
								float num14 = uIManager.faceSpeedMultiplier * _003Ctimer_003E5__2;
								if (!(0f > num14))
								{
									if (num14 > 1f)
									{
										num14 = 1f;
									}
								}
								else
								{
									num14 = 0f;
								}
								if (0f > num14 || num14 > 1f)
								{
								}
								if ((object)faceRect == null)
								{
									goto IL_055f;
								}
								faceRect.anchoredPosition = anchoredPosition;
							}
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
			}
			else
			{
				_ = nowTo;
				if ((object)nowImg != null)
				{
					nowImg.color = (Color)(&color);
					_ = poseTo;
					if ((object)poseImg != null)
					{
						poseImg.color = (Color)(&color);
						if (changeImg != null)
						{
							_ = changeTo;
							if ((object)changeImg == null)
							{
								goto IL_055f;
							}
							changeImg.color = (Color)(&color);
						}
						if (faceRect != null)
						{
							if ((object)faceRect == null)
							{
								goto IL_055f;
							}
							faceRect.anchoredPosition = anchoredPosition;
						}
						goto IL_0551;
					}
				}
			}
			goto IL_055f;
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
	private sealed class _003CGainPopRoutine_003Ed__46 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public TextMeshProUGUI target;

		public float amount;

		public Color color;

		public UIManager _003C_003E4__this;

		private RectTransform _003CtargetRect_003E5__2;

		private GameObject _003Cgo_003E5__3;

		private RectTransform _003Crect_003E5__4;

		private TextMeshProUGUI _003Cpop_003E5__5;

		private Vector2 _003CbasePos_003E5__6;

		private Vector3 _003CbaseScale_003E5__7;

		private Vector2 _003Cstart_003E5__8;

		private Vector2 _003Ccenter_003E5__9;

		private float _003Ct_003E5__10;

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
		public _003CGainPopRoutine_003Ed__46(int _003C_003E1__state)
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
			//IL_0a59: Expected I4, but got I8
			//IL_0e10: Expected I4, but got Obj
			//IL_0073: Expected VT, but got Obj
			//IL_0d17: Expected F4, but got VT
			//IL_0d20: Unknown result type (might be due to invalid IL or missing references)
			//IL_0d25: Expected VT, but got Unknown
			//IL_0d58: Expected VT, but got I
			//IL_0d72: Expected VT, but got I4
			//IL_0d80: Expected Obj, but got VT
			//IL_0b2f: Expected VT, but got I4
			//IL_0b3d: Expected Obj, but got VT
			//IL_0b9e: Expected F4, but got I4
			//IL_00c7: Expected I, but got Obj
			//IL_00d7: Expected Obj, but got I
			//IL_0ed5: Expected F4, but got VT
			//IL_0ee3: Expected VT, but got F4
			//IL_0f1a: Unknown result type (might be due to invalid IL or missing references)
			//IL_0f1f: Expected Obj, but got Unknown
			//IL_0f39: Expected VT, but got I4
			//IL_0f47: Expected Obj, but got VT
			//IL_0bf4: Unknown result type (might be due to invalid IL or missing references)
			//IL_0bf9: Expected VT, but got Unknown
			//IL_0c33: Unknown result type (might be due to invalid IL or missing references)
			//IL_0c38: Expected VT, but got Unknown
			//IL_0c7a: Expected VT, but got I4
			//IL_0c88: Expected Obj, but got VT
			//IL_0f8c: Expected Obj, but got VT
			//IL_055a: Expected I, but got Obj
			//IL_0573: Unknown result type (might be due to invalid IL or missing references)
			//IL_0578: Expected Obj, but got Unknown
			//IL_05d1: Expected I, but got Obj
			//IL_0618: Unknown result type (might be due to invalid IL or missing references)
			//IL_061d: Expected VT, but got Unknown
			//IL_0627: Expected F4, but got VT
			//IL_069e: Expected VT, but got F4
			//IL_06a4: Expected VT, but got I
			//IL_085b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0860: Expected Obj, but got Unknown
			//IL_086a: Expected VT, but got Obj
			//IL_0890: Expected F4, but got I
			//IL_08a0: Expected VT, but got I
			//IL_08b2: Expected VT, but got I
			//IL_08fd: Unknown result type (might be due to invalid IL or missing references)
			//IL_0902: Expected Obj, but got Unknown
			//IL_090c: Expected VT, but got Obj
			//IL_0934: Expected VT, but got I
			//IL_0974: Expected VT, but got I
			//IL_097e: Expected VT, but got F4
			//IL_073a: Unknown result type (might be due to invalid IL or missing references)
			//IL_073f: Expected VT, but got Unknown
			//IL_074c: Expected VT, but got F4
			//IL_075f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0764: Expected VT, but got Unknown
			//IL_0786: Expected native int or pointer, but got VT
			//IL_0a23: Expected VT, but got I4
			//IL_07ad: Expected Obj, but got VT
			//IL_07cb: Expected F4, but got I
			//IL_07d4: Unknown result type (might be due to invalid IL or missing references)
			//IL_07d9: Expected VT, but got Unknown
			UIManager uIManager = _003C_003E4__this;
			Transform transform;
			Type key;
			NullReferenceException ex;
			Type typeFromHandle2;
			Vector2 vector = default;
			object obj4 = default;
			object obj;
			float num6;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)target != null)
				{
					RectTransform rectTransform = target.rectTransform;
					_003CtargetRect_003E5__2 = rectTransform;
					Type[] array = new Type[1];
					Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					if (array != null)
					{
						bool flag = (object)typeFromHandle == null;
						typeFromHandle2 = typeof(RectTransform);
						if (!flag)
						{
							nint num = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v937 @ rdx_v63 (Il2CppClass<System.Type[]>)+40]");
							obj = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj2 = default;
							bool flag2 = obj2 == null;
							typeFromHandle2 = typeFromHandle;
							IntPtr intPtr = default;
							nint num2 = intPtr;
							Dictionary<object, (Vector2, Vector3)> dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)typeFromHandle;
							if (flag2)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								Type type = default;
								throw type;
							}
						}
						if (array.Length <= 0)
						{
							throw new IndexOutOfRangeException();
						}
						array[0] = typeFromHandle;
						GameObject gameObject = new GameObject("GainPop", array);
						_003Cgo_003E5__3 = gameObject;
						if ((object)_003Cgo_003E5__3 != null)
						{
							transform = _003Cgo_003E5__3.transform;
							if ((object)transform == null)
							{
								_003Crect_003E5__4 = (RectTransform)transform;
							}
							else
							{
								bool flag3 = (object)transform.GetType() != typeof(RectTransform);
								Transform transform2 = null;
								if (!flag3)
								{
									transform2 = transform;
								}
								bool flag4 = (object)transform2 == null;
								key = typeof(RectTransform);
								if (flag4)
								{
									goto IL_0f64;
								}
								_003Crect_003E5__4 = (RectTransform)transform2;
								bool flag5 = (object)transform.GetType() != typeof(RectTransform);
								Transform transform3 = null;
								if (!flag5)
								{
									transform3 = transform;
								}
								bool flag6 = (object)transform3 == null;
								ex = (NullReferenceException)(object)transform;
								typeFromHandle2 = typeof(RectTransform);
								if (flag6)
								{
									goto IL_0f7b;
								}
							}
							if ((object)_003CtargetRect_003E5__2 != null)
							{
								Transform parent = _003CtargetRect_003E5__2.parent;
								if ((object)_003Crect_003E5__4 != null)
								{
									_003Crect_003E5__4.SetParent(parent, worldPositionStays: false);
									if ((object)_003CtargetRect_003E5__2 != null)
									{
										Vector2 anchorMin = _003CtargetRect_003E5__2.anchorMin;
										if ((object)_003Crect_003E5__4 != null)
										{
											_003Crect_003E5__4.anchorMin = anchorMin;
											if ((object)_003CtargetRect_003E5__2 != null)
											{
												Vector2 anchorMax = _003CtargetRect_003E5__2.anchorMax;
												if ((object)_003Crect_003E5__4 != null)
												{
													_003Crect_003E5__4.anchorMax = anchorMax;
													if ((object)_003Crect_003E5__4 != null)
													{
														_003Crect_003E5__4.pivot = vector;
														if ((object)_003Crect_003E5__4 != null)
														{
															_003Crect_003E5__4.sizeDelta = vector;
															if ((object)_003Cgo_003E5__3 != null)
															{
																TextMeshProUGUI textMeshProUGUI = _003Cgo_003E5__3.AddComponent<TextMeshProUGUI>();
																_003Cpop_003E5__5 = textMeshProUGUI;
																TextMeshProUGUI textMeshProUGUI2 = target;
																if ((object)target != null && (object)_003Cpop_003E5__5 != null)
																{
																	_003Cpop_003E5__5.font = ((TMP_Text)textMeshProUGUI2).m_fontAsset;
																	TextMeshProUGUI textMeshProUGUI3 = target;
																	if ((object)target != null && (object)_003Cpop_003E5__5 != null)
																	{
																		float num3 = ((TMP_Text)textMeshProUGUI3).m_fontSize * 0.9f;
																		_003Cpop_003E5__5.fontSize = num3;
																		if ((object)_003Cpop_003E5__5 != null)
																		{
																			_003Cpop_003E5__5.fontStyle = FontStyles.Bold;
																			if ((object)_003Cpop_003E5__5 != null)
																			{
																				_003Cpop_003E5__5.alignment = TextAlignmentOptions.Center;
																				TextMeshProUGUI textMeshProUGUI4 = _003Cpop_003E5__5;
																				if ((object)_003Cpop_003E5__5 != null)
																				{
																					nint num4 = (nint)textMeshProUGUI4;
																					_003Cpop_003E5__5.raycastTarget = false;
																					object obj3 = obj4 + 32;
																					TextMeshProUGUI textMeshProUGUI5 = _003Cpop_003E5__5;
																					_ = amount;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
																					object arg = default;
																					string text = $"+{arg:0.#}";
																					if ((object)_003Cpop_003E5__5 != null)
																					{
																						nint num5 = (nint)textMeshProUGUI5;
																						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1246 @ r8_v30 (Il2CppClass<TMPro.TextMeshProUGUI>)+558]");
																						nint num2 = 0;
																						_003Cpop_003E5__5.text = text;
																						if ((object)_003Cpop_003E5__5 != null)
																						{
																							Color color = (Color)(obj4 - 96);
																							num6 = (float)this.color;
																							_ = this.color;
																							_003Cpop_003E5__5.color = color;
																							if ((object)_003C_003E4__this != null && uIManager.smRest != null)
																							{
																								bool flag7 = uIManager.smRest.ContainsKey(_003CtargetRect_003E5__2);
																								Vector2 vector2 = (Vector2)num3;
																								(Vector2, Vector3) tuple = ((Vector2, Vector3))0;
																								Dictionary<object, (Vector2, Vector3)> dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)uIManager.smRest;
																								if (flag7)
																								{
																									goto IL_0823;
																								}
																								bool flag8 = (object)_003CtargetRect_003E5__2 == null;
																								typeFromHandle2 = (Type)(object)_003CtargetRect_003E5__2;
																								if (!flag8)
																								{
																									Vector2 anchoredPosition = _003CtargetRect_003E5__2.anchoredPosition;
																									bool flag9 = (object)_003CtargetRect_003E5__2 == null;
																									typeFromHandle2 = (Type)(object)_003CtargetRect_003E5__2;
																									if (!flag9)
																									{
																										Vector3 localScale = _003CtargetRect_003E5__2.localScale;
																										Vector3 item = (Vector3)(obj4 - 96);
																										vector2 = (Vector2)localScale.x;
																										_ = localScale.z;
																										(Vector2, Vector3) tuple2 = ((Vector2, Vector3))(obj4 - 64);
																										_ = 0;
																										_ = 0;
																										_ = localScale.x;
																										*((Vector2, Vector3)*)(nint)tuple2 = (anchoredPosition, item);
																										bool flag10 = uIManager.smRest == null;
																										typeFromHandle2 = (Type)tuple2;
																										if (!flag10)
																										{
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
																											num6 = 0f;
																											tuple = ((Vector2, Vector3))(obj4 - 96);
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
																											_ = 0;
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-30]");
																											_ = 0;
																											((Dictionary<object, (Vector2, Vector3)>)(object)uIManager.smRest)[(object)_003CtargetRect_003E5__2] = tuple;
																											num2 = 0;
																											dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)uIManager.smRest;
																											goto IL_0823;
																										}
																									}
																								}
																								ex = new NullReferenceException();
																								goto IL_0f7b;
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
								}
							}
						}
					}
				}
				goto IL_0e02;
			}
			if (_003C_003E1__state != 1)
			{
				goto IL_0dbc;
			}
			_003C_003E1__state = -1;
			float deltaTime = Time.deltaTime;
			num6 = deltaTime + _003Ct_003E5__10;
			_003Ct_003E5__10 = num6;
			goto IL_0ea9;
			IL_0ea9:
			if (0.9f > _003Ct_003E5__10)
			{
				Vector2 vector2 = _003Cstart_003E5__8;
				float num7 = _003Ct_003E5__10 / 0.9f;
				num6 = num7 * 50f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UIManager+<GainPopRoutine>d__46)+80]");
				float num8 = 0f + num6;
				bool flag11 = (object)_003Crect_003E5__4 == null;
				nint num2 = 0;
				obj = target;
				Dictionary<object, (Vector2, Vector3)> dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)_003Crect_003E5__4;
				if (!flag11)
				{
					_003Crect_003E5__4.anchoredPosition = vector;
					bool flag12 = (object)_003Cpop_003E5__5 == null;
					vector2 = vector;
					(Vector2, Vector3) tuple = ((Vector2, Vector3))0;
					num2 = 0;
					obj = vector;
					dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)_003Cpop_003E5__5;
					if (!flag12)
					{
						float num9 = num7 * num7;
						float alpha = 1f - num9;
						_003Cpop_003E5__5.alpha = alpha;
						bool flag13 = !(0.25f > num7);
						float num10 = 0f;
						if (!flag13)
						{
							float num11 = num7 * 4f;
							float num12 = num11 * (float)Math.PI;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
							num10 = num12 * 0.15f;
						}
						num6 = (float)_003CbaseScale_003E5__7;
						vector2 = (Vector2)(num10 + 1f);
						_ = _003CbaseScale_003E5__7;
						float num13 = (float)_003CbaseScale_003E5__7 * (float)vector2;
						num8 = (float)vector * (float)vector2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UIManager+<GainPopRoutine>d__46)+78]");
						object obj5 = 0 * vector2;
						bool flag14 = (object)_003CtargetRect_003E5__2 == null;
						tuple = ((Vector2, Vector3))0;
						num2 = 0;
						obj = vector;
						dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)_003CtargetRect_003E5__2;
						if (!flag14)
						{
							Vector3 vector3 = (Vector3)(obj4 - 96);
							_003CtargetRect_003E5__2.localScale = vector3;
							num6 = (float)_003Ccenter_003E5__9 * num10;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UIManager+<GainPopRoutine>d__46)+88]");
							vector2 = (Vector2)(0 * num10);
							num8 = (float)_003CbasePos_003E5__6 - num6;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UIManager+<GainPopRoutine>d__46)+6C]");
							num13 = 0f - (float)vector2;
							bool flag15 = (object)_003CtargetRect_003E5__2 == null;
							tuple = ((Vector2, Vector3))0;
							num2 = 0;
							obj = vector3;
							dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)_003CtargetRect_003E5__2;
							if (!flag15)
							{
								_003CtargetRect_003E5__2.anchoredPosition = vector;
								_003C_003E2__current = null;
								_003C_003E1__state = 1;
								return true;
							}
						}
					}
				}
			}
			else
			{
				bool flag16 = (object)_003CtargetRect_003E5__2 == null;
				nint num2 = 0;
				obj = target;
				Dictionary<object, (Vector2, Vector3)> dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)_003CtargetRect_003E5__2;
				if (!flag16)
				{
					num6 = (float)_003CbaseScale_003E5__7;
					Vector3 vector4 = (Vector3)(obj4 - 96);
					_ = _003CbaseScale_003E5__7;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UIManager+<GainPopRoutine>d__46)+78]");
					_ = 0;
					_003CtargetRect_003E5__2.localScale = vector4;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UIManager+<GainPopRoutine>d__46)+6C]");
					Vector2 vector2 = (Vector2)0;
					bool flag17 = (object)_003CtargetRect_003E5__2 == null;
					(Vector2, Vector3) tuple = ((Vector2, Vector3))0;
					num2 = 0;
					obj = vector4;
					dictionary = (Dictionary<object, (Vector2, Vector3)>)(object)_003CtargetRect_003E5__2;
					if (!flag17)
					{
						_003CtargetRect_003E5__2.anchoredPosition = vector;
						UnityEngine.Object.Destroy(_003Cgo_003E5__3);
						goto IL_0dbc;
					}
				}
			}
			goto IL_0dca;
			IL_0dca:
			throw new NullReferenceException();
			IL_0f7b:
			transform = (Transform)((Dictionary<RectTransform, (Vector2, Vector3)>)(object)ex)[(RectTransform)(object)typeFromHandle2];
			key = typeFromHandle2;
			goto IL_0f64;
			IL_0823:
			obj = uIManager.smRest;
			if (uIManager.smRest != null)
			{
				Dictionary<object, (Vector2, Vector3)> dictionary = (Dictionary<object, (Vector2, Vector3)>)(obj4 - 64);
				(Vector2, Vector3) tuple = ((Vector2, Vector3))_003CtargetRect_003E5__2;
				(Vector2, Vector3) tuple3 = dictionary[uIManager.smRest];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
				num6 = 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-3C]");
				Vector2 vector2 = (Vector2)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-40]");
				_003CbasePos_003E5__6 = (Vector2)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-3C]");
				_ = 0;
				obj = uIManager.smRest;
				bool flag18 = uIManager.smRest == null;
				nint num2 = 0;
				if (!flag18)
				{
					dictionary = (Dictionary<object, (Vector2, Vector3)>)(obj4 - 64);
					tuple = ((Vector2, Vector3))_003CtargetRect_003E5__2;
					(Vector2, Vector3) tuple4 = dictionary[uIManager.smRest];
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-38]");
					_003CbaseScale_003E5__7 = (Vector3)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v7 @ rsp-30]");
					_ = 0;
					num6 = (float)_003CbasePos_003E5__6 + (float)uIManager.gainPopOffset;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UIManager+<GainPopRoutine>d__46)+6C]");
					nint num14 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v38 @ r14_v1 (UIManager)+34]");
					vector2 = (Vector2)(num14 + 0);
					_003Cstart_003E5__8 = (Vector2)num6;
					bool flag19 = (object)target == null;
					num2 = 0;
					obj = target;
					if (!flag19)
					{
						Bounds textBounds = target.textBounds;
						_003Ccenter_003E5__9 = textBounds.m_Center;
						vector2 = textBounds.m_Center * _003CbaseScale_003E5__7;
						float num15 = (float)vector;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (UIManager+<GainPopRoutine>d__46)+74]");
						num6 = num15 * 0f;
						_003Ct_003E5__10 = 0f;
						_003Ccenter_003E5__9 = vector2;
						tuple = ((Vector2, Vector3))0;
						goto IL_0ea9;
					}
				}
			}
			goto IL_0dca;
			IL_0dbc:
			return false;
			IL_0e02:
			NullReferenceException ex2 = new NullReferenceException();
			return (byte)(int)ex2 != 0;
			IL_0f64:
			(Vector2, Vector3) tuple5 = ((Dictionary<RectTransform, (Vector2, Vector3)>)(object)transform)[(RectTransform)(object)key];
			goto IL_0e02;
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

	[Header("Text UI")]
	[SerializeField]
	private TextMeshProUGUI S;

	[SerializeField]
	private TextMeshProUGUI M;

	[Header("S/M Gain Pop")]
	[Tooltip("Where the floating +0.5 appears, relative to the S/M number")]
	[SerializeField]
	private Vector2 gainPopOffset = (Vector2)1116471296;

	[SerializeField]
	private Color sGainColor;

	[SerializeField]
	private Color mGainColor;

	private float shownS;

	private float shownM;

	private readonly Dictionary<RectTransform, (Vector2 pos, Vector3 scale)> smRest;

	[Header("Now")]
	[SerializeField]
	private RectTransform nowTransform;

	[SerializeField]
	private Image nowImage;

	[SerializeField]
	private Vector2 moveOffset;

	[SerializeField]
	private float fadeSpeed;

	[SerializeField]
	private float pauseTime;

	[Header("Pose Images")]
	[SerializeField]
	private Image[] poseImages;

	[Header("Next Btn")]
	[SerializeField]
	private Image nextButtonImage;

	[SerializeField]
	private Button nextButton;

	[SerializeField]
	private Sprite finishButtonSprite;

	[Header("script")]
	[SerializeField]
	private FadeInOut fadeInOut;

	[Header("Pose Controller")]
	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private FaceController faceController;

	[SerializeField]
	private ActionOrderManager actionOrderManager;

	[SerializeField]
	private Image changeImage;

	[Header("Face")]
	[SerializeField]
	private RectTransform faceTransform;

	[SerializeField]
	private Vector2 faceOffset;

	[SerializeField]
	private float faceSpeedMultiplier;

	private int currentPose;

	private bool isAnimating;

	private bool skipPoseTalk;

	private bool isFinishing;

	private Vector2 faceOriginalPos;

	private bool lockedForSleep;

	public RectTransform FaceTransform => faceTransform;

	public int CurrentPose => currentPose;

	public bool IsChangingPose { get; private set; }

	public RectTransform SRect
	{
		get
		{
			if (S != null)
			{
				if ((object)S != null)
				{
					return S.rectTransform;
				}
				return (RectTransform)(object)new NullReferenceException();
			}
			return null;
		}
	}

	public RectTransform MRect
	{
		get
		{
			if (M != null)
			{
				if ((object)M != null)
				{
					return M.rectTransform;
				}
				return (RectTransform)(object)new NullReferenceException();
			}
			return null;
		}
	}

	public RectTransform NextRect
	{
		get
		{
			RectTransform rectTransform;
			if (nextButton != null)
			{
				if ((object)nextButton != null)
				{
					Transform transform = nextButton.transform;
					if ((object)transform == null)
					{
						goto IL_00ba;
					}
					bool flag = (object)transform.GetType() != typeof(RectTransform);
					rectTransform = null;
					if (!flag)
					{
						rectTransform = (RectTransform)transform;
					}
					if ((object)rectTransform != null)
					{
						goto IL_0104;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				}
				return (RectTransform)(object)new NullReferenceException();
			}
			goto IL_00ba;
			IL_00ba:
			rectTransform = null;
			goto IL_0104;
			IL_0104:
			return rectTransform;
		}
	}

	private unsafe void Start()
	{
		//IL_009d: Expected VT, but got Ref
		UpdateSM();
		if (faceTransform != null)
		{
			Vector2 anchoredPosition = faceTransform.anchoredPosition;
			faceOriginalPos = anchoredPosition;
		}
		if (changeImage != null)
		{
			Color color = changeImage.color;
			object obj = default;
			changeImage.color = (Color)(&obj);
			GameObject gameObject = changeImage.gameObject;
			gameObject.SetActive(value: false);
		}
	}

	public unsafe void UpdateSM()
	{
		//IL_0060: Expected I, but got Obj
		//IL_011d: Expected VT, but got Ref
		//IL_01be: Expected VT, but got Ref
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		TextMeshProUGUI s = S;
		DataManager instance2 = DataManager.instance;
		PlayerData nowPlayer2 = instance2.nowPlayer;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg = default;
		string text = $"{arg}%";
		nint num = (nint)s;
		s.text = text;
		Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
		object arg2 = default;
		string text2 = $"{arg2}%";
		M.text = text2;
		Color color = default;
		if (!(shownS < 0f))
		{
			float num2 = shownS + 0.0001f;
			if (nowPlayer.s > num2)
			{
				float amount = nowPlayer.s - shownS;
				IEnumerator routine = GainPopRoutine(S, amount, (Color)(&color));
				Coroutine coroutine = StartCoroutine(routine);
				color = sGainColor;
			}
		}
		if (!(shownM < 0f))
		{
			float num3 = shownM + 0.0001f;
			if (nowPlayer2.m > num3)
			{
				float amount2 = nowPlayer2.m - shownM;
				IEnumerator routine2 = GainPopRoutine(M, amount2, (Color)(&color));
				Coroutine coroutine2 = StartCoroutine(routine2);
			}
		}
		shownS = nowPlayer.s;
		shownM = nowPlayer2.m;
	}

	[IteratorStateMachine(typeof(_003CGainPopRoutine_003Ed__46))]
	private IEnumerator GainPopRoutine(TextMeshProUGUI target, float amount, Color color)
	{
		//IL_0040: Expected VT, but got F4
		_003CGainPopRoutine_003Ed__46 obj = new _003CGainPopRoutine_003Ed__46(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.target = target;
			obj.amount = amount;
			obj.color = (Color)color.r;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	public void OnNextButtonClicked()
	{
		if (isAnimating || lockedForSleep)
		{
			return;
		}
		if (currentPose < 3)
		{
			if (!skipPoseTalk)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180595B20");
				UnityEngine.Object obj = default;
				if (obj != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180595B20");
					Action proceed = () =>
					{
						skipPoseTalk = true;
						OnNextButtonClicked();
						skipPoseTalk = false;
					};
					int nextPose = currentPose + 1;
					PoseChangeTalk poseChangeTalk = default;
					if (poseChangeTalk.TryPlay(nextPose, proceed))
					{
						return;
					}
				}
			}
			if (currentPose < 3)
			{
				IEnumerator routine = AnimateNow();
				Coroutine coroutine = StartCoroutine(routine);
				return;
			}
		}
		if (!(actionOrderManager == null))
		{
			actionOrderManager.EndSession(0f);
		}
		else if (!isFinishing)
		{
			isFinishing = true;
			isAnimating = true;
			if (nextButton != null)
			{
				nextButton.interactable = false;
			}
			DataManager instance = DataManager.instance;
			instance.nowPlayer.shopState = 1;
			TimeSlotCard.GoToLobby();
		}
	}

	public void ChangePoseByArin()
	{
		if (!isAnimating && currentPose < 3)
		{
			IsChangingPose = true;
			IEnumerator routine = AnimateNow();
			Coroutine coroutine = StartCoroutine(routine);
		}
	}

	public unsafe bool ChangePoseInstant()
	{
		//IL_044f: Expected I4, but got Obj
		//IL_00e5: Expected Obj, but got I4
		//IL_02c6: Expected VT, but got Ref
		//IL_0318: Expected VT, but got Ref
		if (!IsChangingPose && currentPose < 3)
		{
			if (currentPose == 2 && finishButtonSprite != null)
			{
				if ((object)nextButtonImage == null)
				{
					goto IL_0441;
				}
				nextButtonImage.sprite = finishButtonSprite;
			}
			Image[] array = poseImages;
			if (poseImages != null)
			{
				object obj = currentPose - 1;
				int num = currentPose;
				int num2 = currentPose + 1;
				currentPose = num2;
				Image[] array2 = poseImages;
				if (poseImages != null)
				{
					if (actionOrderManager != null)
					{
						if ((object)actionOrderManager == null)
						{
							goto IL_0441;
						}
						actionOrderManager.ClearSelection();
					}
					if (ActionListPanel.Instance != null)
					{
						if ((object)ActionListPanel.Instance == null)
						{
							goto IL_0441;
						}
						ActionListPanel.Instance.Hide();
					}
					if (bodyPoseController != null)
					{
						if ((object)bodyPoseController == null)
						{
							goto IL_0441;
						}
						bodyPoseController.HideCurrentTargets();
					}
					if ((object)nowTransform != null)
					{
						Vector2 anchoredPosition = nowTransform.anchoredPosition;
						Vector2 anchoredPosition2 = default;
						nowTransform.anchoredPosition = anchoredPosition2;
						if ((object)array[obj] != null)
						{
							Color color = array[obj].color;
							object obj2 = default;
							array[obj].color = (Color)(&obj2);
							if ((object)array2[num] != null)
							{
								Color color2 = array2[num].color;
								array2[num].color = (Color)(&obj2);
								if (bodyPoseController != null)
								{
									if ((object)bodyPoseController == null)
									{
										goto IL_0441;
									}
									bodyPoseController.SetPose(currentPose);
								}
								if (!(faceController != null))
								{
									goto IL_0413;
								}
								if ((object)faceController != null)
								{
									faceController.PlayForPose(currentPose, isSub2_2: false);
									if ((object)faceController != null)
									{
										faceController.ApplyPoseSlots(currentPose);
										goto IL_0413;
									}
								}
							}
						}
					}
				}
			}
			goto IL_0441;
		}
		return false;
		IL_0441:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
		IL_0413:
		return true;
	}

	[IteratorStateMachine(typeof(_003CAnimateNow_003Ed__50))]
	private IEnumerator AnimateNow()
	{
		_003CAnimateNow_003Ed__50 obj = new _003CAnimateNow_003Ed__50(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		return obj;
	}

	public void FinishSession()
	{
		if (!isFinishing)
		{
			isFinishing = true;
			isAnimating = true;
			if (nextButton != null)
			{
				nextButton.interactable = false;
			}
			DataManager instance = DataManager.instance;
			instance.nowPlayer.shopState = 1;
			TimeSlotCard.GoToLobby();
		}
	}

	private void Update()
	{
		if (!(nextButton != null) || !(MassageStateManager.Instance != null))
		{
			return;
		}
		MassageStateManager massageStateManager = MassageStateManager.Instance;
		MassageState massageState = massageStateManager.State;
		bool flag = massageState.relaxation < 100f;
		bool flag2 = !flag;
		if (flag2 != lockedForSleep)
		{
			lockedForSleep = flag2;
			bool interactable = false;
			if (!flag2)
			{
				bool flag3 = !isAnimating;
				interactable = flag3;
			}
			nextButton.interactable = interactable;
		}
	}

	public void SetNextButtonLocked(bool locked)
	{
		isAnimating = locked;
		if (nextButton != null)
		{
			bool interactable = false;
			if (!locked)
			{
				bool flag = !lockedForSleep;
				interactable = flag;
			}
			nextButton.interactable = interactable;
		}
	}

	[IteratorStateMachine(typeof(_003CFadeStep_003Ed__55))]
	private IEnumerator FadeStep(Image nowImg, float nowFrom, float nowTo, Image poseImg, float poseFrom, float poseTo, Image changeImg = null, float changeFrom = 0f, float changeTo = 0f, RectTransform faceRect = null, Vector2 faceFrom = default(Vector2), Vector2 faceTo = default(Vector2))
	{
		//IL_002e: Expected Obj, but got F4
		//IL_0055: Expected F4, but got Obj
		//IL_0062: Expected F4, but got VT
		//IL_006f: Expected Obj, but got VT
		//IL_0081: Expected F4, but got I
		_003CFadeStep_003Ed__55 obj = new _003CFadeStep_003Ed__55(0);
		if (obj != null)
		{
			obj._003C_003E4__this = this;
			obj.nowImg = nowImg;
			obj.poseImg = (Image)changeTo;
			obj.nowFrom = nowFrom;
			obj.nowTo = nowTo;
			obj.poseFrom = (float)faceRect;
			obj.poseTo = (float)faceFrom;
			obj.changeImg = (Image)faceTo;
			IntPtr intPtr = default;
			obj.changeFrom = (nint)intPtr;
			float changeTo2 = default;
			obj.changeTo = changeTo2;
			RectTransform faceRect2 = default;
			obj.faceRect = faceRect2;
			Vector2 faceFrom2 = default;
			obj.faceFrom = faceFrom2;
			Vector2 faceTo2 = default;
			obj.faceTo = faceTo2;
			return obj;
		}
		return (IEnumerator)new NullReferenceException();
	}

	public UIManager()
	{
		//IL_0080: Expected VT, but got I4
		//IL_0010: Expected VT, but got I4
		//IL_0052: Expected VT, but got I8
		Color color = default;
		sGainColor = color;
		shownS = -1f;
		shownM = -1f;
		mGainColor = color;
		Dictionary<RectTransform, (Vector2, Vector3)> dictionary = new Dictionary<RectTransform, (Vector2, Vector3)>();
		smRest = dictionary;
		moveOffset = (Vector2)1121189888;
		fadeSpeed = 3f;
		pauseTime = 0.15f;
		poseImages = new Image[3];
		faceOffset = (Vector2)3287941120L;
		_ = 0;
		faceSpeedMultiplier = 1.5f;
		currentPose = 1;
	}
}

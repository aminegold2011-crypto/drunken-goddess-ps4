using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class LobbyToast : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CRun_003Ed__12 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LobbyToast _003C_003E4__this;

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
			public _003CRun_003Ed__12(int _003C_003E1__state)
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
				//IL_01c0: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_02d8: Expected I4, but got Obj
				//IL_0188: Expected I4, but got I8
				//IL_002c: Unknown result type (might be due to invalid IL or missing references)
				//IL_0031: Expected Obj, but got Unknown
				//IL_00a6: Expected I4, but got I8
				//IL_0296: Expected Obj, but got I
				//IL_023e: Expected Obj, but got I
				//IL_006e: Expected I4, but got I8
				//IL_0134: Expected Obj, but got I
				Component component = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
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
								goto IL_0173;
							}
							_003C_003E1__state = -1;
							float unscaledDeltaTime = Time.unscaledDeltaTime;
							float num = unscaledDeltaTime + _003Ct_003E5__2;
							_003Ct_003E5__2 = num;
						}
						else
						{
							_003C_003E1__state = -1;
							_003Ct_003E5__2 = 0f;
						}
						if ((object)_003C_003E4__this != null)
						{
							if (!(1.4f > _003Ct_003E5__2))
							{
								GameObject gameObject = _003C_003E4__this.gameObject;
								UnityEngine.Object.Destroy(gameObject);
								goto IL_0173;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.Component)+20]");
							if ((nint)0 != 0)
							{
								float num2 = _003Ct_003E5__2 / 1.4f;
								float alpha = 1f - num2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.Component)+20]");
								((CanvasGroup)0).alpha = alpha;
								_003C_003E2__current = null;
								_003C_003E1__state = 3;
								return true;
							}
						}
						goto IL_02ca;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime2 = Time.unscaledDeltaTime;
					float num3 = unscaledDeltaTime2 + _003Ct_003E5__2;
					_003Ct_003E5__2 = num3;
				}
				else
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = 0f;
				}
				if ((object)_003C_003E4__this != null)
				{
					if (0.35f > _003Ct_003E5__2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.Component)+20]");
						if ((nint)0 != 0)
						{
							float alpha2 = _003Ct_003E5__2 / 0.35f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.Component)+20]");
							((CanvasGroup)0).alpha = alpha2;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
					else
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.Component)+20]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.Component)+20]");
							((CanvasGroup)0).alpha = 1f;
							WaitForSecondsRealtime waitForSecondsRealtime = new WaitForSecondsRealtime(3.5f);
							_003C_003E2__current = waitForSecondsRealtime;
							_003C_003E1__state = 2;
							return true;
						}
					}
				}
				goto IL_02ca;
				IL_0173:
				return false;
				IL_02ca:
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

		private const float FadeIn = 0.35f;

		private const float Hold = 3.5f;

		private const float FadeOut = 1.4f;

		private const int SortingOrder = 15;

		private const float Scale = 0.85f;

		private static readonly int FontSize;

		private static readonly float IconSize;

		private const float StripAlpha = 0.85f;

		private const string StripSprite = "UI/NoticeStrip";

		private static Sprite _ring;

		private CanvasGroup _group;

		public unsafe static LobbyToast Show(string message, Font font, Vector2 offset)
		{
			//IL_005e: Expected VT, but got Obj
			//IL_00cf: Expected I, but got Obj
			//IL_00df: Expected Obj, but got I
			//IL_0110: Expected Obj, but got I
			//IL_0173: Expected VT, but got Obj
			//IL_01b4: Expected I, but got Obj
			//IL_01c4: Expected Obj, but got I
			//IL_01f5: Expected Obj, but got I
			//IL_0258: Expected VT, but got Obj
			//IL_0299: Expected I, but got Obj
			//IL_02a9: Expected Obj, but got I
			//IL_02da: Expected Obj, but got I
			//IL_035a: Expected I, but got Obj
			//IL_03a2: Expected I, but got Obj
			//IL_03a8: Expected Obj, but got I
			//IL_0408: Expected I, but got Obj
			//IL_040e: Expected Obj, but got I
			//IL_0444: Expected VT, but got F4
			//IL_0489: Expected I, but got Obj
			//IL_048f: Expected Obj, but got I
			//IL_04fb: Expected VT, but got Obj
			//IL_051f: Expected F4, but got I4
			//IL_0524: Expected I, but got Obj
			//IL_0621: Expected F4, but got I4
			//IL_062e: Expected I, but got Obj
			//IL_0582: Expected I, but got Obj
			//IL_0592: Expected Obj, but got I
			//IL_05c4: Expected F4, but got I4
			//IL_05d1: Expected I, but got Obj
			//IL_05e1: Expected Obj, but got I
			//IL_0662: Expected VT, but got Obj
			//IL_0742: Expected F4, but got I4
			//IL_074f: Expected I, but got Obj
			//IL_06a3: Expected I, but got Obj
			//IL_06b3: Expected Obj, but got I
			//IL_06e5: Expected F4, but got I4
			//IL_06f2: Expected I, but got Obj
			//IL_0702: Expected Obj, but got I
			//IL_0783: Expected VT, but got Obj
			//IL_0863: Expected F4, but got I4
			//IL_0870: Expected I, but got Obj
			//IL_07c4: Expected I, but got Obj
			//IL_07d4: Expected Obj, but got I
			//IL_0806: Expected F4, but got I4
			//IL_0813: Expected I, but got Obj
			//IL_0823: Expected Obj, but got I
			//IL_08a4: Expected VT, but got Obj
			//IL_0984: Expected F4, but got I4
			//IL_0991: Expected I, but got Obj
			//IL_08e5: Expected I, but got Obj
			//IL_08f5: Expected Obj, but got I
			//IL_0927: Expected F4, but got I4
			//IL_0934: Expected I, but got Obj
			//IL_0944: Expected Obj, but got I
			//IL_09ee: Expected F4, but got I4
			//IL_09f3: Expected I, but got Obj
			//IL_0a47: Expected F4, but got I4
			//IL_0a54: Expected I, but got Obj
			//IL_162d: Expected F4, but got I4
			//IL_1632: Expected I, but got Obj
			//IL_1640: Expected I, but got Obj
			//IL_0ad7: Expected VT, but got F4
			//IL_0ae4: Expected VT, but got F4
			//IL_0af6: Expected VT, but got F4
			//IL_0b06: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b0b: Expected Obj, but got Unknown
			//IL_0b1b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0b20: Expected F4, but got Unknown
			//IL_0b2d: Expected VT, but got F4
			//IL_0b5b: Expected I, but got Obj
			//IL_0b61: Expected Obj, but got I
			//IL_0c5b: Expected F4, but got I
			//IL_0c68: Expected VT, but got Ref
			//IL_0bdb: Expected F4, but got I
			//IL_0be8: Expected VT, but got Ref
			//IL_0c7d: Expected F4, but got I
			//IL_0bfd: Expected F4, but got I
			//IL_168e: Expected Obj, but got I4
			//IL_1696: Expected Obj, but got I4
			//IL_169e: Expected Obj, but got I4
			//IL_0d4e: Expected Obj, but got I
			//IL_0dac: Expected VT, but got Obj
			//IL_0e2e: Expected I, but got Obj
			//IL_0e3e: Expected Obj, but got I
			//IL_0e80: Expected Obj, but got I
			//IL_0efc: Expected VT, but got Obj
			//IL_0f3d: Expected I, but got Obj
			//IL_0f4d: Expected Obj, but got I
			//IL_0f8f: Expected Obj, but got I
			//IL_100b: Expected VT, but got Obj
			//IL_104c: Expected I, but got Obj
			//IL_105c: Expected Obj, but got I
			//IL_109e: Expected Obj, but got I
			//IL_1140: Expected I, but got Obj
			//IL_1191: Expected I, but got Obj
			//IL_1203: Expected I, but got Obj
			//IL_1209: Expected Obj, but got I
			//IL_123e: Expected F4, but got I
			//IL_124b: Expected VT, but got Ref
			//IL_1253: Expected I, but got Obj
			//IL_1263: Expected Obj, but got I
			//IL_1291: Expected I, but got Obj
			//IL_12af: Expected I, but got Obj
			//IL_12bf: Expected Obj, but got I
			//IL_130d: Expected I, but got Obj
			//IL_1384: Expected I, but got Obj
			//IL_1720: Expected I, but got Obj
			//IL_1740: Expected F4, but got I
			//IL_1761: Expected I, but got Obj
			//IL_1769: Expected Obj, but got I
			//IL_13ca: Expected VT, but got F4
			//IL_179a: Expected VT, but got F4
			//IL_17ad: Expected I, but got Obj
			//IL_17cd: Expected F4, but got I
			//IL_17da: Expected VT, but got F4
			//IL_17e7: Expected VT, but got F4
			//IL_1410: Expected I, but got Obj
			//IL_1484: Expected I, but got Obj
			//IL_148a: Expected Obj, but got I
			bool flag = font == null;
			bool flag2 = !flag;
			Font font2 = font;
			if (!flag2)
			{
				Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
				font2 = builtinResource;
			}
			Type[] array = new Type[3];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Canvas));
			bool flag3 = array == null;
			string text = null;
			Type[] array2 = null;
			GameObject typeFromHandle2 = (GameObject)(object)typeof(Canvas);
			if (!flag3)
			{
				bool flag4 = (object)typeFromHandle == null;
				string text2 = null;
				Type typeFromHandle3 = typeof(Canvas);
				if (!flag4)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v546 @ rdx_v147 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag5 = obj == null;
					typeFromHandle3 = typeFromHandle;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v546 @ rdx_v147 (Il2CppClass<System.Type[]>)+40]");
					string text3 = (string)0;
					array2 = null;
					Type type = typeFromHandle;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type2 = default;
						throw type2;
					}
				}
				bool flag6 = array.Length <= 0;
				array2 = null;
				if (!flag6)
				{
					array[0] = typeFromHandle;
					Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasScaler));
					bool flag7 = (object)typeFromHandle4 == null;
					text2 = null;
					typeFromHandle3 = typeof(CanvasScaler);
					if (!flag7)
					{
						nint num2 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v857 @ rdx_v145 (Il2CppClass<System.Type[]>)+40]");
						text2 = (string)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj2 = default;
						bool flag8 = obj2 == null;
						typeFromHandle3 = typeFromHandle4;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v857 @ rdx_v145 (Il2CppClass<System.Type[]>)+40]");
						string text4 = (string)0;
						array2 = null;
						Type type3 = typeFromHandle4;
						if (flag8)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type4 = default;
							throw type4;
						}
					}
					bool flag9 = array.Length <= 1;
					array2 = null;
					if (!flag9)
					{
						array[1] = typeFromHandle4;
						Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(CanvasGroup));
						bool flag10 = (object)typeFromHandle5 == null;
						text2 = null;
						typeFromHandle3 = typeof(CanvasGroup);
						if (!flag10)
						{
							nint num3 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1087 @ rdx_v143 (Il2CppClass<System.Type[]>)+40]");
							text2 = (string)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj3 = default;
							bool flag11 = obj3 == null;
							typeFromHandle3 = typeFromHandle5;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1087 @ rdx_v143 (Il2CppClass<System.Type[]>)+40]");
							string text5 = (string)0;
							array2 = null;
							Type type5 = typeFromHandle5;
							if (flag11)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								Type type6 = default;
								throw type6;
							}
						}
						bool flag12 = array.Length <= 2;
						array2 = null;
						if (!flag12)
						{
							array[2] = typeFromHandle5;
							GameObject gameObject = new GameObject("LobbyToast", array);
							bool flag13 = (object)gameObject == null;
							nint num4 = unchecked((nint)null);
							text = "LobbyToast";
							array2 = array;
							typeFromHandle2 = gameObject;
							if (!flag13)
							{
								Canvas component = gameObject.GetComponent<Canvas>();
								bool flag14 = (object)component == null;
								num4 = unchecked((nint)null);
								text = (string)0;
								array2 = array;
								typeFromHandle2 = gameObject;
								if (!flag14)
								{
									component.renderMode = RenderMode.ScreenSpaceOverlay;
									component.sortingOrder = 15;
									CanvasScaler component2 = gameObject.GetComponent<CanvasScaler>();
									bool flag15 = (object)component2 == null;
									num4 = unchecked((nint)null);
									text = (string)0;
									array2 = null;
									typeFromHandle2 = gameObject;
									if (!flag15)
									{
										component2.m_UiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
										float num5 = default;
										component2.referenceResolution = (Vector2)num5;
										component2.m_MatchWidthOrHeight = 0.5f;
										CanvasGroup component3 = gameObject.GetComponent<CanvasGroup>();
										bool flag16 = (object)component3 == null;
										float num6 = num5;
										float num7 = 1080f;
										num4 = unchecked((nint)null);
										text = (string)0;
										array2 = null;
										typeFromHandle2 = gameObject;
										if (!flag16)
										{
											component3.alpha = 0f;
											component3.blocksRaycasts = false;
											component3.interactable = false;
											Type[] array3 = new Type[4];
											Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
											bool flag17 = array3 == null;
											num6 = num5;
											num7 = 0f;
											num4 = unchecked((nint)null);
											text = null;
											array2 = null;
											typeFromHandle2 = (GameObject)(object)typeof(RectTransform);
											if (!flag17)
											{
												bool flag18 = (object)typeFromHandle6 == null;
												text2 = null;
												typeFromHandle3 = typeof(RectTransform);
												GameObject gameObject2;
												if (!flag18)
												{
													nint num8 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1486 @ rdx_v141 (Il2CppClass<System.Type[]>)+40]");
													text2 = (string)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj4 = default;
													bool flag19 = obj4 == null;
													typeFromHandle3 = typeFromHandle6;
													num6 = num5;
													num7 = 0f;
													gameObject2 = gameObject;
													num4 = unchecked((nint)null);
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1486 @ rdx_v141 (Il2CppClass<System.Type[]>)+40]");
													string text6 = (string)0;
													array2 = null;
													Type type7 = typeFromHandle6;
													if (flag19)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type8 = default;
														throw type8;
													}
												}
												bool flag20 = array3.Length <= 0;
												num6 = num5;
												num7 = 0f;
												gameObject2 = gameObject;
												num4 = unchecked((nint)null);
												array2 = null;
												if (!flag20)
												{
													array3[0] = typeFromHandle6;
													Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
													bool flag21 = (object)typeFromHandle7 == null;
													text2 = null;
													typeFromHandle3 = typeof(Image);
													if (!flag21)
													{
														nint num9 = (nint)array3;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1514 @ rdx_v139 (Il2CppClass<System.Type[]>)+40]");
														text2 = (string)0;
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
														object obj5 = default;
														bool flag22 = obj5 == null;
														typeFromHandle3 = typeFromHandle7;
														num6 = num5;
														num7 = 0f;
														gameObject2 = gameObject;
														num4 = unchecked((nint)null);
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1514 @ rdx_v139 (Il2CppClass<System.Type[]>)+40]");
														string text7 = (string)0;
														array2 = null;
														Type type9 = typeFromHandle7;
														if (flag22)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
															Type type10 = default;
															throw type10;
														}
													}
													bool flag23 = array3.Length <= 1;
													num6 = num5;
													num7 = 0f;
													gameObject2 = gameObject;
													num4 = unchecked((nint)null);
													array2 = null;
													if (!flag23)
													{
														array3[1] = typeFromHandle7;
														Type typeFromHandle8 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(HorizontalLayoutGroup));
														bool flag24 = (object)typeFromHandle8 == null;
														text2 = null;
														typeFromHandle3 = typeof(HorizontalLayoutGroup);
														if (!flag24)
														{
															nint num10 = (nint)array3;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1542 @ rdx_v137 (Il2CppClass<System.Type[]>)+40]");
															text2 = (string)0;
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
															object obj6 = default;
															bool flag25 = obj6 == null;
															typeFromHandle3 = typeFromHandle8;
															num6 = num5;
															num7 = 0f;
															gameObject2 = gameObject;
															num4 = unchecked((nint)null);
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1542 @ rdx_v137 (Il2CppClass<System.Type[]>)+40]");
															string text8 = (string)0;
															array2 = null;
															Type type11 = typeFromHandle8;
															if (flag25)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																Type type12 = default;
																throw type12;
															}
														}
														bool flag26 = array3.Length <= 2;
														num6 = num5;
														num7 = 0f;
														gameObject2 = gameObject;
														num4 = unchecked((nint)null);
														array2 = null;
														if (!flag26)
														{
															array3[2] = typeFromHandle8;
															Type typeFromHandle9 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(ContentSizeFitter));
															bool flag27 = (object)typeFromHandle9 == null;
															text2 = null;
															typeFromHandle3 = typeof(ContentSizeFitter);
															if (!flag27)
															{
																nint num11 = (nint)array3;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1570 @ rdx_v135 (Il2CppClass<System.Type[]>)+40]");
																text2 = (string)0;
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																object obj7 = default;
																bool flag28 = obj7 == null;
																typeFromHandle3 = typeFromHandle9;
																num6 = num5;
																num7 = 0f;
																gameObject2 = gameObject;
																num4 = unchecked((nint)null);
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1570 @ rdx_v135 (Il2CppClass<System.Type[]>)+40]");
																string text9 = (string)0;
																array2 = null;
																Type type13 = typeFromHandle9;
																if (flag28)
																{
																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																	object obj8 = default;
																	throw obj8;
																}
															}
															bool flag29 = array3.Length <= 3;
															num6 = num5;
															num7 = 0f;
															gameObject2 = gameObject;
															num4 = unchecked((nint)null);
															array2 = null;
															if (!flag29)
															{
																array3[3] = typeFromHandle9;
																GameObject gameObject3 = new GameObject("Strip", array3);
																bool flag30 = (object)gameObject3 == null;
																num6 = num5;
																num7 = 0f;
																num4 = unchecked((nint)null);
																text = "Strip";
																array2 = array3;
																typeFromHandle2 = gameObject3;
																if (!flag30)
																{
																	Transform transform = gameObject3.transform;
																	bool flag31 = (object)transform == null;
																	num6 = num5;
																	num7 = 0f;
																	gameObject2 = gameObject;
																	num4 = unchecked((nint)null);
																	array2 = array3;
																	if (!flag31)
																	{
																		bool flag32 = (object)transform.GetType() != typeof(RectTransform);
																		Transform transform2 = null;
																		if (!flag32)
																		{
																			transform2 = transform;
																		}
																		bool flag33 = (object)transform2 == null;
																		num6 = num5;
																		num7 = 0f;
																		num4 = unchecked((nint)null);
																		nint num12 = (nint)typeof(RectTransform);
																		array2 = array3;
																		if (flag33)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																			LobbyToast result = default;
																			return result;
																		}
																		Transform parent = gameObject.transform;
																		transform2.SetParent(parent, worldPositionStays: false);
																		((RectTransform)transform2).pivot = (Vector2)num5;
																		((RectTransform)transform2).anchorMax = (Vector2)num5;
																		((RectTransform)transform2).anchorMin = (Vector2)num5;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
																		object obj10 = default;
																		object obj9 = obj10 & 0;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
																		num7 = obj9 ^ 0;
																		((RectTransform)transform2).anchoredPosition = (Vector2)num5;
																		Image component4 = gameObject3.GetComponent<Image>();
																		bool flag34 = (object)component4 == null;
																		num6 = num5;
																		num4 = unchecked((nint)null);
																		text = (string)0;
																		array2 = null;
																		typeFromHandle2 = gameObject3;
																		if (!flag34)
																		{
																			component4.raycastTarget = false;
																			HorizontalLayoutGroup component5 = gameObject3.GetComponent<HorizontalLayoutGroup>();
																			Sprite sprite = Resources.Load<Sprite>("UI/NoticeStrip");
																			float num13 = default;
																			int num14;
																			int num15;
																			int num16;
																			if (!(sprite != null))
																			{
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45310]");
																				num6 = 0f;
																				component4.color = (Color)(&num13);
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45310]");
																				num13 = 0f;
																				num14 = 12;
																				num15 = 26;
																				num16 = 18;
																			}
																			else
																			{
																				component4.sprite = sprite;
																				component4.type = Image.Type.Sliced;
																				component4.pixelsPerUnitMultiplier = 1.1764705f;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44C90]");
																				num6 = 0f;
																				component4.color = (Color)(&num13);
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44C90]");
																				num13 = 0f;
																				num7 = 1.1764705f;
																				num14 = 18;
																				num15 = 70;
																				num16 = 22;
																			}
																			RectOffset padding = Pad(num16, num15, num14, num14);
																			bool flag35 = (object)component5 == null;
																			num4 = num14;
																			text = (string)num15;
																			array2 = (Type[])num14;
																			typeFromHandle2 = (GameObject)num16;
																			if (!flag35)
																			{
																				component5.padding = padding;
																				component5.spacing = 10.200001f;
																				component5.childAlignment = TextAnchor.MiddleLeft;
																				component5.childControlHeight = true;
																				component5.childControlWidth = true;
																				component5.childForceExpandHeight = false;
																				component5.childForceExpandWidth = false;
																				ContentSizeFitter component6 = gameObject3.GetComponent<ContentSizeFitter>();
																				bool flag36 = (object)component6 == null;
																				num7 = 10.200001f;
																				num4 = num14;
																				text = (string)0;
																				array2 = null;
																				typeFromHandle2 = gameObject3;
																				if (!flag36)
																				{
																					component6.horizontalFit = ContentSizeFitter.FitMode.PreferredSize;
																					component6.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
																					Type[] array4 = new Type[3];
																					Type typeFromHandle10 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																					bool flag37 = array4 == null;
																					num7 = 10.200001f;
																					num4 = num14;
																					text = null;
																					array2 = null;
																					typeFromHandle2 = (GameObject)(object)typeof(RectTransform);
																					if (!flag37)
																					{
																						bool flag38 = (object)typeFromHandle10 == null;
																						text2 = null;
																						typeFromHandle3 = typeof(RectTransform);
																						if (!flag38)
																						{
																							nint num17 = (nint)array4;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1792 @ rdx_v127 (Il2CppClass<System.Type[]>)+40]");
																							text2 = (string)0;
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																							object obj11 = default;
																							bool flag39 = obj11 == null;
																							typeFromHandle3 = typeFromHandle10;
																							num7 = 10.200001f;
																							num4 = num14;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1792 @ rdx_v127 (Il2CppClass<System.Type[]>)+40]");
																							text = (string)0;
																							array2 = null;
																							typeFromHandle2 = (GameObject)(object)typeFromHandle10;
																							if (flag39)
																							{
																								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																								Type type14 = default;
																								throw type14;
																							}
																						}
																						bool flag40 = array4.Length <= 0;
																						num7 = 10.200001f;
																						gameObject2 = gameObject;
																						num4 = num14;
																						array2 = null;
																						if (!flag40)
																						{
																							array4[0] = typeFromHandle10;
																							Type typeFromHandle11 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
																							bool flag41 = (object)typeFromHandle11 == null;
																							text2 = null;
																							typeFromHandle3 = typeof(Image);
																							if (!flag41)
																							{
																								nint num18 = (nint)array4;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1820 @ rdx_v125 (Il2CppClass<System.Type[]>)+40]");
																								text2 = (string)0;
																								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																								object obj12 = default;
																								bool flag42 = obj12 == null;
																								typeFromHandle3 = typeFromHandle11;
																								num7 = 10.200001f;
																								num4 = num14;
																								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1820 @ rdx_v125 (Il2CppClass<System.Type[]>)+40]");
																								string text10 = (string)0;
																								array2 = null;
																								Type type15 = typeFromHandle11;
																								if (flag42)
																								{
																									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																									Type type16 = default;
																									throw type16;
																								}
																							}
																							bool flag43 = array4.Length <= 1;
																							num7 = 10.200001f;
																							gameObject2 = gameObject;
																							num4 = num14;
																							array2 = null;
																							if (!flag43)
																							{
																								array4[1] = typeFromHandle11;
																								Type typeFromHandle12 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
																								bool flag44 = (object)typeFromHandle12 == null;
																								text2 = null;
																								typeFromHandle3 = typeof(LayoutElement);
																								if (!flag44)
																								{
																									nint num19 = (nint)array4;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1848 @ rdx_v123 (Il2CppClass<System.Type[]>)+40]");
																									text2 = (string)0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																									object obj13 = default;
																									bool flag45 = obj13 == null;
																									typeFromHandle3 = typeFromHandle12;
																									num7 = 10.200001f;
																									num4 = num14;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1848 @ rdx_v123 (Il2CppClass<System.Type[]>)+40]");
																									string text11 = (string)0;
																									array2 = null;
																									Type type17 = typeFromHandle12;
																									if (flag45)
																									{
																										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																										object obj14 = default;
																										throw obj14;
																									}
																								}
																								bool flag46 = array4.Length <= 2;
																								num7 = 10.200001f;
																								gameObject2 = gameObject;
																								num4 = num14;
																								array2 = null;
																								if (!flag46)
																								{
																									array4[2] = typeFromHandle12;
																									GameObject gameObject4 = new GameObject("Icon", array4);
																									bool flag47 = (object)gameObject4 == null;
																									num7 = 10.200001f;
																									num4 = unchecked((nint)null);
																									text = "Icon";
																									array2 = array4;
																									typeFromHandle2 = gameObject4;
																									if (!flag47)
																									{
																										Transform transform3 = gameObject4.transform;
																										bool flag48 = (object)transform3 == null;
																										num7 = 10.200001f;
																										num4 = unchecked((nint)null);
																										text = null;
																										array2 = array4;
																										typeFromHandle2 = gameObject4;
																										if (!flag48)
																										{
																											transform3.SetParent(transform2, worldPositionStays: false);
																											Image component7 = gameObject4.GetComponent<Image>();
																											Sprite sprite2 = RingSprite();
																											bool flag49 = (object)component7 == null;
																											num7 = 10.200001f;
																											num4 = unchecked((nint)null);
																											text = (string)0;
																											array2 = null;
																											typeFromHandle2 = null;
																											if (!flag49)
																											{
																												component7.sprite = sprite2;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
																												num6 = 0f;
																												component7.color = (Color)(&num13);
																												nint num20 = (nint)component7;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1891 @ r8_v48 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
																												array2 = (Type[])0;
																												component7.raycastTarget = false;
																												LayoutElement component8 = gameObject4.GetComponent<LayoutElement>();
																												nint num21 = (nint)typeof(LobbyToast);
																												bool flag50 = (object)component8 == null;
																												num7 = 10.200001f;
																												num4 = unchecked((nint)null);
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v327 @ rcx_v115 (Il2CppClass<WRMY.Lobby.LobbyToast>)+B8]");
																												text = (string)0;
																												typeFromHandle2 = (GameObject)(object)typeof(LobbyToast);
																												if (!flag50)
																												{
																													component8.preferredHeight = IconSize;
																													component8.preferredWidth = IconSize;
																													component8.minHeight = IconSize;
																													nint num22 = (nint)component8;
																													component8.minWidth = IconSize;
																													Transform transform4 = gameObject4.transform;
																													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
																													int size = default;
																													FontStyle style = default;
																													Text text12 = NewText("I", transform4, font2, "i", size, style);
																													bool flag51 = (object)text12 == null;
																													num6 = 20.400002f;
																													num7 = IconSize;
																													num4 = unchecked((nint)"i");
																													text = (string)(object)transform4;
																													array2 = (Type[])(object)font2;
																													typeFromHandle2 = (GameObject)(object)"I";
																													if (!flag51)
																													{
																														RectTransform rectTransform = text12.rectTransform;
																														nint num23 = (nint)typeof(Vector2);
																														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v331 @ rcx_v125 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																														nint num24 = 0;
																														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v274 @ rdx_v108 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																														num7 = 0f;
																														bool flag52 = (object)rectTransform == null;
																														num6 = 20.400002f;
																														num4 = unchecked((nint)"i");
																														text = (string)num24;
																														array2 = (Type[])(object)font2;
																														typeFromHandle2 = (GameObject)(object)typeof(Vector2);
																														if (!flag52)
																														{
																															rectTransform.anchorMin = (Vector2)num5;
																															rectTransform.anchorMax = (Vector2)num5;
																															nint num25 = (nint)typeof(Vector2);
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1997 @ rax_v147 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																															nint num26 = 0;
																															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1998 @ rcx_v130 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																															num7 = 0f;
																															rectTransform.offsetMax = (Vector2)num5;
																															rectTransform.offsetMin = (Vector2)num5;
																															text12.alignment = TextAnchor.MiddleCenter;
																															Text text13 = NewText("Message", transform2, font2, message, size, style);
																															bool flag53 = (object)text13 == null;
																															num6 = num5;
																															num4 = (nint)message;
																															text = (string)(object)transform2;
																															array2 = (Type[])(object)font2;
																															typeFromHandle2 = (GameObject)(object)"Message";
																															if (!flag53)
																															{
																																text13.alignment = TextAnchor.MiddleLeft;
																																text13.horizontalOverflow = HorizontalWrapMode.Overflow;
																																LobbyToast lobbyToast = gameObject.AddComponent<LobbyToast>();
																																bool flag54 = (object)lobbyToast == null;
																																num6 = num5;
																																num4 = (nint)message;
																																text = (string)0;
																																array2 = null;
																																typeFromHandle2 = gameObject;
																																if (!flag54)
																																{
																																	lobbyToast._group = component3;
																																	_003CRun_003Ed__12 obj15 = new _003CRun_003Ed__12(0);
																																	obj15._003C_003E1__state = 0;
																																	obj15._003C_003E4__this = lobbyToast;
																																	Coroutine coroutine = lobbyToast.StartCoroutine(obj15);
																																	return lobbyToast;
																																}
																															}
																														}
																													}
																												}
																											}
																										}
																									}
																									goto IL_14e9;
																								}
																							}
																						}
																						goto IL_14cd;
																					}
																				}
																			}
																		}
																	}
																	else
																	{
																		Transform transform5 = gameObject2.transform;
																		text = null;
																		typeFromHandle2 = gameObject2;
																	}
																}
																goto IL_14e9;
															}
														}
													}
												}
												goto IL_14cd;
											}
										}
									}
								}
							}
							goto IL_14e9;
						}
					}
				}
				goto IL_14cd;
			}
			goto IL_14e9;
			IL_14e9:
			throw new NullReferenceException();
			IL_14cd:
			throw new IndexOutOfRangeException();
		}

		[IteratorStateMachine(typeof(_003CRun_003Ed__12))]
		private IEnumerator Run()
		{
			_003CRun_003Ed__12 obj = new _003CRun_003Ed__12(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private static RectOffset Pad(int left, int right, int top, int bottom)
		{
			int num2 = default;
			float num = (float)num2 * 0.85f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			float num3 = (float)right * 0.85f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			float num4 = (float)top * 0.85f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			float num5 = (float)bottom * 0.85f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			int left2 = default;
			int right2 = default;
			int top2 = default;
			int bottom2 = default;
			return new RectOffset(left2, right2, top2, bottom2);
		}

		private unsafe static Text NewText(string name, Transform parent, Font font, string value, int size, FontStyle style)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_004a: Expected VT, but got Obj
			//IL_007d: Expected I, but got Obj
			//IL_008d: Expected Obj, but got I
			//IL_00be: Expected VT, but got Obj
			//IL_010f: Expected VT, but got Obj
			//IL_013d: Expected I, but got Obj
			//IL_014d: Expected Obj, but got I
			//IL_0203: Expected VT, but got Obj
			//IL_0247: Expected VT, but got Obj
			//IL_0298: Expected Obj, but got I
			//IL_02a0: Expected VT, but got Obj
			//IL_02f4: Expected VT, but got Ref
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			Font font2 = font;
			string text = value;
			string text2 = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v155 @ rdx_v26 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag2 = obj == null;
					font2 = font;
					text = value;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type = default;
						throw type;
					}
				}
				if (array.Length > 0)
				{
					array[0] = typeFromHandle;
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
					if ((object)typeFromHandle2 != null)
					{
						nint num2 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v318 @ rdx_v24 (Il2CppClass<System.Type[]>)+40]");
						object obj2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj3 = default;
						bool flag3 = obj3 == null;
						font2 = font;
						text = value;
						Type type2 = typeFromHandle2;
						if (flag3)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							object obj4 = default;
							throw obj4;
						}
					}
					if (array.Length > 1)
					{
						array[1] = typeFromHandle2;
						GameObject gameObject = new GameObject(name, array);
						bool flag4 = (object)gameObject == null;
						font2 = (Font)(object)array;
						text = null;
						text2 = name;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag4)
						{
							Transform transform = gameObject.transform;
							bool flag5 = (object)transform == null;
							font2 = (Font)(object)array;
							text = null;
							text2 = null;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag5)
							{
								transform.SetParent(parent, worldPositionStays: false);
								Text component = gameObject.GetComponent<Text>();
								bool flag6 = (object)component == null;
								font2 = null;
								text = null;
								text2 = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag6)
								{
									component.font = font;
									component.text = value;
									int fontSize = default;
									component.fontSize = fontSize;
									FontStyle fontStyle = default;
									component.fontStyle = fontStyle;
									object obj5 = default;
									component.color = (Color)(&obj5);
									component.raycastTarget = false;
									return component;
								}
							}
						}
						goto IL_0307;
					}
				}
				return (Text)(object)new IndexOutOfRangeException();
			}
			goto IL_0307;
			IL_0307:
			throw new NullReferenceException();
		}

		private unsafe static Sprite RingSprite()
		{
			//IL_008b: Expected Obj, but got I4
			//IL_0094: Expected Obj, but got I4
			//IL_00a2: Expected I, but got Obj
			//IL_0315: Expected Obj, but got I4
			//IL_00ba: Expected F4, but got I4
			//IL_016b: Expected I, but got Obj
			//IL_0179: Unknown result type (might be due to invalid IL or missing references)
			//IL_017e: Expected Obj, but got Unknown
			//IL_01b2: Unknown result type (might be due to invalid IL or missing references)
			//IL_01b7: Expected Obj, but got Unknown
			//IL_01c0: Unknown result type (might be due to invalid IL or missing references)
			//IL_01c5: Expected Obj, but got Unknown
			//IL_021b: Expected VT, but got Ref
			if (_ring == null)
			{
				bool mipChain = default;
				Texture2D texture2D = new Texture2D(64, 64, TextureFormat.RGBA32, mipChain);
				if ((object)texture2D != null)
				{
					texture2D.wrapMode = TextureWrapMode.Clamp;
					Color32[] array = new Color32[4096];
					object obj = 0;
					object obj2 = 0;
					nint num = (nint)typeof(Color32[]);
					object obj4 = default;
					Vector2 pivot = default;
					while (true)
					{
						float num2 = (float)obj2 - 31.5f;
						float num3 = num2 * num2;
						object obj3 = 0;
						nint num12;
						while (true)
						{
							float num4 = (float)obj3 - 31.5f;
							float num5 = num4 * num4;
							float num6 = num5 + num3;
							float num7;
							if (!(0f > num6))
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtss xmm0,xmm1\"");
								num7 = 0f;
							}
							else
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B36D8");
								num7 = num6;
							}
							float num8 = 31f - num7;
							float num9 = num8 + 0.5f;
							if (0f > num9 || num9 > 1f)
							{
							}
							float num10 = num7 - 26.5f;
							float num11 = num10 + 0.5f;
							if (0f > num11 || num11 > 1f)
							{
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvttss2si eax,xmm0\"");
							if (array == null)
							{
								break;
							}
							num12 = (nint)(obj + obj3);
							obj3++;
							_ = 65535;
							bool flag = (nint)obj3 < 64;
							num = num12;
							if (flag)
							{
								continue;
							}
							goto IL_01a9;
						}
						break;
						IL_01a9:
						obj2++;
						obj += 64;
						bool flag2 = (nint)obj < 4096;
						num = num12;
						if (!flag2)
						{
							texture2D.SetPixels32(array);
							texture2D.Apply();
							Sprite ring = Sprite.Create(texture2D, (Rect)(&obj4), pivot, 100f);
							_ring = ring;
							return _ring;
						}
					}
				}
				return (Sprite)(object)new NullReferenceException();
			}
			return _ring;
		}

		static LobbyToast()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			int fontSize = default;
			FontSize = fontSize;
			IconSize = 28.900002f;
		}
	}
}

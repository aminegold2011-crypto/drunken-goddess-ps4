using System;
using System.Globalization;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class HStatusPage : MonoBehaviour
	{
		private const float W = 1437f;

		private const float H = 972f;

		private const string Res = "HStatus/";

		private static readonly string[] CensorFiles = new string[5] { "Censor1", "Censor2a", "Censor2b", "Censor3a", "Censor3b" };

		private static readonly Vector2[] CensorPos;

		private static readonly int[] CensorGroup;

		private static readonly Rect TitleRect;

		private static readonly Rect ViewRect;

		private static readonly Rect BarRect;

		private static readonly Color Pink;

		private static readonly Color Ink;

		private static readonly Vector2 GlobalXButton;

		private static readonly Vector2 GlobalArin;

		private Hstatus1Manager _old;

		private RectTransform _root;

		private RectTransform _censorRoot;

		private RectTransform _content;

		private ScrollRect _scroll;

		private Text _title;

		private Image[] _censors;

		private Font _font;

		private int _lang = -1;

		private bool _dirty;

		private const float HeaderH = 42f;

		private const float ColY = 50f;

		private const float RowsY = 92f;

		private const float LabelW = 158f;

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Boot()
		{
			UnityAction<Scene, LoadSceneMode> value = (UnityAction<Scene, LoadSceneMode>)(object)new UnityAction<Scene, System.Int32Enum>(OnSceneLoaded);
			SceneManager.sceneLoaded -= value;
			UnityAction<Scene, LoadSceneMode> value2 = (UnityAction<Scene, LoadSceneMode>)(object)new UnityAction<Scene, System.Int32Enum>(OnSceneLoaded);
			SceneManager.sceneLoaded += value2;
			Scene activeScene = SceneManager.GetActiveScene();
			OnSceneLoaded(activeScene, LoadSceneMode.Single);
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			//IL_006f: Expected Obj, but got I4
			//IL_0078: Expected Obj, but got I4
			//IL_01f2: Unknown result type (might be due to invalid IL or missing references)
			//IL_01f7: Expected Obj, but got Unknown
			Scene scene2 = default;
			if (!scene2.IsValid() || !scene2.isLoaded)
			{
				return;
			}
			string text = scene2.name;
			if (!(text == "Lobby"))
			{
				return;
			}
			Transform[] array = Resources.FindObjectsOfTypeAll<Transform>();
			object obj = 0;
			object obj2 = 0;
			object obj3 = default;
			while (true)
			{
				if ((nint)obj2 < array.Length)
				{
					if (array[obj] != null)
					{
						GameObject gameObject = array[obj].gameObject;
						Scene scene3 = gameObject.scene;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181BBCFA0");
						if (obj3 == null)
						{
							string text2 = array[obj].name;
							if (text2 == "H-Status_O")
							{
								Transform parent = array[obj].parent;
								if (parent != null)
								{
									Transform parent2 = array[obj].parent;
									string text3 = parent2.name;
									if (!(text3 != "PC"))
									{
										HStatusPage component = array[obj].GetComponent<HStatusPage>();
										if (component == null)
										{
											GameObject gameObject2 = array[obj].gameObject;
											HStatusPage hStatusPage = gameObject2.AddComponent<HStatusPage>();
										}
										break;
									}
								}
							}
						}
					}
					obj++;
					obj2 = obj;
					continue;
				}
				Debug.LogWarning("[HStatusPage] Canvas/PC/H-Status_O was not found.");
				break;
			}
		}

		private void OnEnable()
		{
			//IL_00d1: Expected I, but got Obj
			//IL_01c7: Expected Obj, but got I
			//IL_0155: Expected Obj, but got I4
			//IL_015e: Expected Obj, but got I4
			//IL_016c: Expected I, but got Obj
			//IL_013b: Expected I, but got Obj
			//IL_0248: Expected Obj, but got I4
			//IL_0251: Expected Obj, but got I4
			//IL_025f: Expected I, but got Obj
			Hstatus1Manager component = GetComponent<Hstatus1Manager>();
			_old = component;
			PlayerData player = EroUnlocks.Player;
			if (player != null)
			{
				EroUnlocks.RaiseHStatus(player, EroUnlocks.NoticeAt.Now);
			}
			Build();
			Refresh();
			Action b = MarkDirty;
			Delegate obj = HStatus.Changed;
			Delegate obj7 = default;
			Delegate obj11 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, b);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						object obj4 = 0;
						object obj5 = 0;
						nint num = (nint)typeof(Action);
						break;
					}
				}
				nint num2 = (nint)typeof(HStatus);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v298 @ rcx_v22 (Il2CppClass<WRMY.Lobby.HStatus>)+B8]");
				object obj6 = (nint)0 + (nint)16;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj7 != obj;
				obj = obj7;
				if (flag3)
				{
					continue;
				}
				Action b2 = MarkDirty;
				Delegate obj8 = EroUnlocks.Changed;
				while (true)
				{
					Delegate obj9 = Delegate.Combine(obj8, b2);
					bool flag4 = (object)obj9 == null;
					Delegate obj10 = null;
					if (!flag4)
					{
						bool flag5 = (object)obj9.GetType() != typeof(Action);
						obj10 = null;
						if (!flag5)
						{
							obj10 = obj9;
						}
						bool flag6 = (object)obj10 == null;
						object obj4 = 0;
						object obj5 = 0;
						nint num = (nint)typeof(Action);
						if (flag6)
						{
							break;
						}
					}
					nint num3 = (nint)typeof(EroUnlocks);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag7 = (object)obj11 != obj8;
					obj8 = obj11;
					if (!flag7)
					{
						return;
					}
				}
				break;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}

		private void OnDisable()
		{
			//IL_0062: Expected I, but got Obj
			//IL_0163: Expected Obj, but got I
			//IL_00fe: Expected I, but got Obj
			//IL_0107: Expected Obj, but got I4
			//IL_0110: Expected Obj, but got I4
			//IL_00df: Expected I, but got Obj
			//IL_01e9: Expected I, but got Obj
			//IL_01f2: Expected Obj, but got I4
			//IL_01fb: Expected Obj, but got I4
			Action value = MarkDirty;
			Delegate obj = HStatus.Changed;
			Delegate obj7 = default;
			Delegate obj11 = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						nint num = (nint)typeof(Action);
						object obj4 = 0;
						object obj5 = 0;
						break;
					}
				}
				nint num2 = (nint)typeof(HStatus);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v197 @ rcx_v13 (Il2CppClass<WRMY.Lobby.HStatus>)+B8]");
				object obj6 = (nint)0 + (nint)16;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj7 != obj;
				obj = obj7;
				if (flag3)
				{
					continue;
				}
				Action value2 = MarkDirty;
				Delegate obj8 = EroUnlocks.Changed;
				while (true)
				{
					Delegate obj9 = Delegate.Remove(obj8, value2);
					bool flag4 = (object)obj9 == null;
					Delegate obj10 = null;
					if (!flag4)
					{
						bool flag5 = (object)obj9.GetType() != typeof(Action);
						obj10 = null;
						if (!flag5)
						{
							obj10 = obj9;
						}
						bool flag6 = (object)obj10 == null;
						nint num = (nint)typeof(Action);
						object obj4 = 0;
						object obj5 = 0;
						if (flag6)
						{
							break;
						}
					}
					nint num3 = (nint)typeof(EroUnlocks);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
					bool flag7 = (object)obj11 != obj8;
					obj8 = obj11;
					if (!flag7)
					{
						return;
					}
				}
				break;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}

		private void MarkDirty()
		{
			_dirty = true;
		}

		private void LateUpdate()
		{
			ForceCommonWindow();
			if (!_dirty)
			{
				int language = UIText.Language;
				if (language == _lang)
				{
					return;
				}
			}
			Refresh();
		}

		private void ForceCommonWindow()
		{
			//IL_0043: Expected I, but got Obj
			//IL_0086: Expected I, but got Obj
			//IL_00b4: Expected I, but got Obj
			//IL_00f7: Expected I, but got Obj
			//IL_05bb: Expected I, but got Obj
			//IL_0125: Expected I, but got Obj
			//IL_05ea: Expected I, but got Obj
			//IL_0159: Expected I, but got Obj
			//IL_063f: Expected I, but got Obj
			//IL_01a4: Expected I, but got Obj
			//IL_01d2: Expected I, but got Obj
			//IL_01f9: Expected I, but got Obj
			//IL_023e: Expected I, but got Obj
			//IL_0265: Expected I, but got Obj
			//IL_02a1: Expected I, but got Obj
			//IL_02e4: Expected I, but got Obj
			//IL_0312: Expected I, but got Obj
			//IL_0442: Expected I, but got Obj
			//IL_0339: Expected I, but got Obj
			//IL_0470: Expected I, but got Obj
			//IL_0367: Expected I, but got Obj
			//IL_069c: Expected Obj, but got I
			//IL_06c1: Expected I, but got Obj
			//IL_0497: Expected I, but got Obj
			//IL_04c5: Expected I, but got Obj
			//IL_06f4: Expected I, but got Obj
			//IL_0749: Expected Obj, but got I
			//IL_076e: Expected I, but got Obj
			//IL_0724: Expected I, but got Obj
			//IL_07a1: Expected I, but got Obj
			//IL_07d1: Expected I, but got Obj
			UnityEngine.Object old = _old;
			if (!(_old != null))
			{
				return;
			}
			Hstatus1Manager old2 = _old;
			bool flag = (object)_old == null;
			nint num = unchecked((nint)null);
			Vector2 vector = default;
			if (!flag)
			{
				old = old2.bgImage;
				bool flag2 = old2.bgImage != null;
				bool flag3 = !flag2;
				num = unchecked((nint)null);
				if (flag3)
				{
					goto IL_0542;
				}
				Hstatus1Manager old3 = _old;
				bool flag4 = (object)_old == null;
				num = unchecked((nint)null);
				if (!flag4)
				{
					old = old3.global;
					bool flag5 = old3.global != null;
					bool flag6 = !flag5;
					num = unchecked((nint)null);
					if (flag6)
					{
						goto IL_0542;
					}
					Hstatus1Manager old4 = _old;
					bool flag7 = (object)_old == null;
					num = unchecked((nint)null);
					if (!flag7)
					{
						Image bgImage = old4.bgImage;
						bool flag8 = (object)old4.bgImage == null;
						num = unchecked((nint)null);
						if (!flag8)
						{
							old = bgImage.m_Sprite;
							bool flag9 = bgImage.m_Sprite != old4.global;
							bool flag10 = !flag9;
							num = unchecked((nint)null);
							if (flag10)
							{
								goto IL_0542;
							}
							Hstatus1Manager old5 = _old;
							bool flag11 = (object)_old == null;
							num = unchecked((nint)null);
							if (!flag11)
							{
								bool flag12 = (object)old5.bgImage == null;
								num = unchecked((nint)null);
								if (!flag12)
								{
									old5.bgImage.sprite = old5.global;
									Hstatus1Manager old6 = _old;
									bool flag13 = (object)_old == null;
									num = unchecked((nint)null);
									if (!flag13)
									{
										bool flag14 = (object)old6.bgImage == null;
										num = unchecked((nint)null);
										if (!flag14)
										{
											old6.bgImage.SetNativeSize();
											Hstatus1Manager old7 = _old;
											bool flag15 = (object)_old == null;
											num = unchecked((nint)null);
											if (!flag15)
											{
												old = old7.xBTN;
												bool flag16 = old7.xBTN != null;
												bool flag17 = !flag16;
												num = unchecked((nint)null);
												if (flag17)
												{
													goto IL_03e4;
												}
												Hstatus1Manager old8 = _old;
												bool flag18 = (object)_old == null;
												num = unchecked((nint)null);
												if (!flag18)
												{
													bool flag19 = (object)old8.xBTN == null;
													num = unchecked((nint)null);
													if (!flag19)
													{
														Transform transform = old8.xBTN.transform;
														nint num2 = (nint)typeof(HStatusPage);
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v784 @ rdx_v34 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
														nint num3 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v186 @ rdx_v35 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+6C]");
														object obj = 0;
														bool flag20 = (object)transform == null;
														old = transform;
														num = (nint)typeof(RectTransform);
														if (!flag20)
														{
															bool flag21 = (object)transform.GetType() != typeof(RectTransform);
															UnityEngine.Object obj2 = null;
															if (!flag21)
															{
																obj2 = transform;
															}
															bool flag22 = (object)obj2 == null;
															old = transform;
															num = (nint)typeof(RectTransform);
															if (!flag22)
															{
																bool flag23 = (object)transform.GetType() != typeof(RectTransform);
																RectTransform rectTransform = null;
																if (!flag23)
																{
																	rectTransform = (RectTransform)transform;
																}
																rectTransform.anchoredPosition = vector;
																Vector2 vector2 = vector;
																old = transform;
																num = unchecked((nint)null);
																goto IL_03e4;
															}
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
															goto IL_07e6;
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
			goto IL_0660;
			IL_03e4:
			Hstatus1Manager old9 = _old;
			if ((object)_old != null)
			{
				old = old9.arin;
				bool flag24 = old9.arin != null;
				bool flag25 = !flag24;
				num = unchecked((nint)null);
				if (flag25)
				{
					goto IL_0542;
				}
				Hstatus1Manager old10 = _old;
				bool flag26 = (object)_old == null;
				num = unchecked((nint)null);
				if (!flag26)
				{
					bool flag27 = (object)old10.arin == null;
					num = unchecked((nint)null);
					if (!flag27)
					{
						Transform transform2 = old10.arin.transform;
						nint num4 = (nint)typeof(HStatusPage);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v821 @ rdx_v28 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
						nint num5 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v187 @ rdx_v29 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+74]");
						object obj = 0;
						bool flag28 = (object)transform2 == null;
						old = transform2;
						num = (nint)typeof(RectTransform);
						if (!flag28)
						{
							bool flag29 = (object)transform2.GetType() != typeof(RectTransform);
							UnityEngine.Object obj3 = null;
							if (!flag29)
							{
								obj3 = transform2;
							}
							bool flag30 = (object)obj3 == null;
							old = transform2;
							num = (nint)typeof(RectTransform);
							if (!flag30)
							{
								bool flag31 = (object)transform2.GetType() != typeof(RectTransform);
								UnityEngine.Object obj4 = null;
								if (!flag31)
								{
									obj4 = transform2;
								}
								((RectTransform)obj4).anchoredPosition = vector;
								Vector2 vector2 = vector;
								old = transform2;
								num = unchecked((nint)null);
								goto IL_0542;
							}
							goto IL_07e6;
						}
					}
				}
			}
			goto IL_0660;
			IL_07e6:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			return;
			IL_0660:
			throw new NullReferenceException();
			IL_0542:
			Transform transform3 = base.transform;
			if ((object)transform3 != null)
			{
				Transform transform4 = transform3.Find("Contents");
				if (!(transform4 != null))
				{
					return;
				}
				bool flag32 = (object)transform4 == null;
				num = unchecked((nint)null);
				if (!flag32)
				{
					GameObject gameObject = transform4.gameObject;
					bool flag33 = (object)gameObject == null;
					num = unchecked((nint)null);
					if (!flag33)
					{
						if (!gameObject.activeSelf)
						{
							return;
						}
						GameObject gameObject2 = transform4.gameObject;
						bool flag34 = (object)gameObject2 == null;
						num = unchecked((nint)null);
						if (!flag34)
						{
							gameObject2.SetActive(value: false);
							return;
						}
					}
				}
			}
			goto IL_0660;
		}

		private unsafe void Build()
		{
			//IL_1535: Expected Obj, but got I
			//IL_156a: Expected Obj, but got I
			//IL_01e8: Expected Obj, but got I
			//IL_06fa: Expected I, but got Obj
			//IL_1688: Expected VT, but got I
			//IL_1688: Expected F4, but got VT
			//IL_16a4: Expected I, but got Obj
			//IL_16bd: Expected F4, but got VT
			//IL_16cd: Expected F4, but got I
			//IL_16dd: Expected Obj, but got I
			//IL_16ed: Expected F4, but got I
			//IL_1716: Expected F4, but got I
			//IL_1716: Expected F4, but got VT
			//IL_15a6: Expected Obj, but got I
			//IL_0242: Expected Obj, but got I
			//IL_0252: Expected Obj, but got I
			//IL_079c: Expected Obj, but got I
			//IL_05a6: Expected Obj, but got I
			//IL_028c: Expected Obj, but got I
			//IL_029c: Expected Obj, but got I
			//IL_05c1: Unknown result type (might be due to invalid IL or missing references)
			//IL_05c6: Expected Obj, but got Unknown
			//IL_07c4: Expected I, but got Obj
			//IL_07d4: Expected F4, but got I
			//IL_07e4: Expected Obj, but got I
			//IL_07f4: Expected Obj, but got I
			//IL_0801: Expected VT, but got Ref
			//IL_0321: Expected F4, but got I
			//IL_0321: Expected F4, but got I
			//IL_0321: Expected Obj, but got I
			//IL_0344: Expected F4, but got I
			//IL_0354: Expected F4, but got I
			//IL_0373: Expected Obj, but got I
			//IL_086c: Expected VT, but got Obj
			//IL_03ad: Expected F4, but got I
			//IL_03bd: Expected F4, but got I
			//IL_0409: Expected F4, but got I
			//IL_0419: Expected F4, but got I
			//IL_041f: Expected Obj, but got I
			//IL_08c5: Expected I, but got Obj
			//IL_08d5: Expected Obj, but got I
			//IL_044f: Expected I, but got Obj
			//IL_045f: Expected Obj, but got I
			//IL_046f: Expected Obj, but got I
			//IL_04a8: Expected F4, but got I
			//IL_04b8: Expected F4, but got I
			//IL_04db: Expected I, but got Obj
			//IL_04eb: Expected Obj, but got I
			//IL_0514: Expected F4, but got I
			//IL_0524: Expected F4, but got I
			//IL_1767: Expected I, but got Obj
			//IL_0554: Unknown result type (might be due to invalid IL or missing references)
			//IL_0559: Expected Obj, but got Unknown
			//IL_0569: Expected F4, but got I
			//IL_0579: Expected F4, but got I
			//IL_17a7: Expected I, but got Obj
			//IL_0abd: Expected VT, but got I4
			//IL_0adb: Expected F4, but got I4
			//IL_0ae3: Expected Obj, but got I4
			//IL_0b0f: Expected VT, but got I4
			//IL_0b2d: Expected F4, but got I4
			//IL_0b35: Expected Obj, but got I4
			//IL_0b61: Expected VT, but got I4
			//IL_17c3: Expected I, but got Obj
			//IL_17e3: Expected Obj, but got I
			//IL_1801: Expected F4, but got I4
			//IL_1809: Expected Obj, but got I
			//IL_0b7f: Expected VT, but got I4
			//IL_0b8d: Expected I, but got Obj
			//IL_0bb7: Expected F4, but got I
			//IL_0bc7: Expected Obj, but got I
			//IL_0be0: Expected Obj, but got I4
			//IL_0c10: Expected VT, but got I4
			//IL_0c39: Expected F4, but got I4
			//IL_0c98: Expected F4, but got I4
			//IL_0cdd: Expected F4, but got I4
			//IL_0d2c: Expected F4, but got I4
			//IL_0d82: Expected F4, but got I4
			//IL_0dd8: Expected F4, but got I4
			//IL_0e2e: Expected F4, but got I4
			//IL_0e6f: Expected I, but got Obj
			//IL_0e88: Expected F4, but got VT
			//IL_0e98: Expected F4, but got I
			//IL_0ea8: Expected Obj, but got I
			//IL_0eb8: Expected F4, but got I
			//IL_0ee1: Expected F4, but got I
			//IL_0ee1: Expected F4, but got VT
			//IL_0f78: Expected Obj, but got I
			//IL_0f9b: Expected I, but got Obj
			//IL_0fab: Expected F4, but got I
			//IL_0fbb: Expected Obj, but got I
			//IL_0fcb: Expected Obj, but got I
			//IL_0fd8: Expected VT, but got Ref
			//IL_103e: Expected VT, but got Obj
			//IL_1097: Expected I, but got Obj
			//IL_10a7: Expected Obj, but got I
			//IL_1162: Expected Obj, but got I
			//IL_11be: Expected VT, but got Obj
			//IL_1226: Expected I, but got Obj
			//IL_1236: Expected Obj, but got I
			//IL_12fb: Expected Obj, but got I
			//IL_13a2: Expected Obj, but got I
			//IL_13cb: Expected I, but got Obj
			//IL_13d4: Expected F4, but got VT
			//IL_13e4: Expected Obj, but got I
			//IL_13f4: Expected Obj, but got I
			//IL_1401: Expected VT, but got Ref
			//IL_1418: Expected Obj, but got Ref
			//IL_1475: Expected Obj, but got I4
			if (!(_root == null))
			{
				return;
			}
			ForceCommonWindow();
			RectTransform censorRoot = NewRoot("HStatusCensor");
			_censorRoot = censorRoot;
			Transform transform = base.transform;
			bool flag = (object)transform == null;
			UnityEngine.Object obj = null;
			RectTransform rectTransform = null;
			Component component = this;
			Transform transform3;
			if (!flag)
			{
				Transform transform2 = transform.Find("Arin");
				bool flag2 = transform2 != null;
				bool flag3 = !flag2;
				rectTransform = null;
				transform3 = transform2;
				if (flag3)
				{
					goto IL_016b;
				}
				bool flag4 = (object)transform2 == null;
				obj = null;
				rectTransform = null;
				component = transform2;
				if (!flag4)
				{
					int siblingIndex = transform2.GetSiblingIndex();
					bool flag5 = (object)_censorRoot == null;
					obj = null;
					rectTransform = null;
					component = transform2;
					if (!flag5)
					{
						int siblingIndex2 = siblingIndex + 1;
						_censorRoot.SetSiblingIndex(siblingIndex2);
						rectTransform = null;
						transform3 = _censorRoot;
						goto IL_016b;
					}
				}
			}
			goto IL_14ec;
			IL_14ec:
			throw new NullReferenceException();
			IL_016b:
			component = transform3;
			obj = (UnityEngine.Object)(object)CensorFiles;
			if (CensorFiles != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+18]");
				Image[] censors = new Image[0];
				_censors = censors;
				RectTransform rectTransform2 = null;
				float num3 = default;
				float num4 = default;
				object obj7 = default;
				Type type = default;
				float h = default;
				int size = default;
				bool flag18 = default;
				Color color = default;
				object obj10 = default;
				Type type3 = default;
				float num25 = default;
				object obj12 = default;
				Type type5 = default;
				object obj14 = default;
				IntPtr intPtr = default;
				float num29 = default;
				while (true)
				{
					component = (Component)(object)typeof(HStatusPage);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rcx_v120 (UnityEngine.Component)+B8]");
					object obj2 = 0;
					obj = (UnityEngine.Object)obj2;
					if (obj2 == null)
					{
						break;
					}
					RectTransform rectTransform3 = rectTransform2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+18]");
					float num5;
					float num6;
					float height;
					RectTransform rectTransform5;
					if ((nint)rectTransform3 < 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rcx_v120 (UnityEngine.Component)+B8]");
						object obj3 = 0;
						obj = (UnityEngine.Object)obj3;
						if (obj3 == null)
						{
							break;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
						string path = "HStatus/" + (string)0;
						Sprite sprite = Resources.Load<Sprite>(path);
						if (sprite != null)
						{
							component = (Component)(object)typeof(HStatusPage);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rcx_v120 (UnityEngine.Component)+B8]");
							object obj4 = 0;
							obj = (UnityEngine.Object)obj4;
							bool flag6 = obj4 == null;
							rectTransform = null;
							if (flag6)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rcx_v120 (UnityEngine.Component)+B8]");
							object obj5 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v528 @ rax_v150+8]");
							obj = (UnityEngine.Object)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v528 @ rax_v150+8]");
							bool flag7 = (nint)0 == 0;
							rectTransform = null;
							if (flag7)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rcx_v120 (UnityEngine.Component)+B8]");
							object obj6 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1915 @ rax_v152+8]");
							component = (Component)0;
							bool flag8 = (object)sprite == null;
							rectTransform = null;
							if (flag8)
							{
								break;
							}
							Rect rect = sprite.rect;
							height = sprite.rect.m_Height;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							nint num = 0;
							RectTransform censorRoot2 = _censorRoot;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							nint num2 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rcx_v120 (UnityEngine.Component)+24+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							RectTransform rectTransform4 = Place((string)num, censorRoot2, num2, 0f, num3, num4);
							bool flag9 = (object)rectTransform4 == null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num5 = 0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rcx_v120 (UnityEngine.Component)+24+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num6 = 0f;
							obj = _censorRoot;
							rectTransform = null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							component = (Component)0;
							if (flag9)
							{
								break;
							}
							GameObject gameObject = rectTransform4.gameObject;
							bool flag10 = (object)gameObject == null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num5 = 0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v618 @ rcx_v120 (UnityEngine.Component)+24+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num6 = 0f;
							obj = null;
							rectTransform = null;
							component = rectTransform4;
							if (flag10)
							{
								break;
							}
							Image image = gameObject.AddComponent<Image>();
							bool flag11 = (object)image == null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num5 = 0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v530 @ rax_v156 (UnityEngine.RectTransform)+24+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num6 = 0f;
							obj = (UnityEngine.Object)0;
							rectTransform = null;
							component = (Component)(object)gameObject;
							if (flag11)
							{
								break;
							}
							image.sprite = sprite;
							nint num7 = (nint)image;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1953 @ r8_v51 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
							rectTransform5 = (RectTransform)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1953 @ r8_v51 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
							rectTransform = (RectTransform)0;
							image.raycastTarget = false;
							Image[] censors2 = _censors;
							bool flag12 = _censors == null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num5 = 0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v531 @ rax_v157 (UnityEngine.GameObject)+24+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num6 = 0f;
							obj = null;
							component = image;
							if (flag12)
							{
								break;
							}
							nint num8 = (nint)censors2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1954 @ rdx_v120 (Il2CppClass<UnityEngine.UI.Image[]>)+40]");
							obj = (UnityEngine.Object)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							bool flag13 = obj7 == null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num5 = 0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v532 @ rax_v158 (UnityEngine.UI.Image)+24+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num6 = 0f;
							component = image;
							if (flag13)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								throw type;
							}
							censors2[(object)rectTransform2] = image;
							rectTransform2 = (RectTransform)(rectTransform2 + 1);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num5 = 0f;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v532 @ rax_v158 (UnityEngine.UI.Image)+24+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							num6 = 0f;
						}
						else
						{
							component = (Component)(object)sprite;
							obj = (UnityEngine.Object)(object)CensorFiles;
							bool flag14 = CensorFiles == null;
							rectTransform = null;
							if (flag14)
							{
								break;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1183 @ rdx_v16 (UnityEngine.Object)+20+v443 @ rbx_v14 (UnityEngine.RectTransform)*8]");
							string message = "[HStatusPage] Missing Resources/HStatus/" + (string)0 + ".png";
							Debug.LogWarning(message);
							rectTransform2 = (RectTransform)(rectTransform2 + 1);
							rectTransform5 = null;
							rectTransform = (RectTransform)(object)".png";
						}
						continue;
					}
					RectTransform root = NewRoot("HStatusLayout");
					_root = root;
					Transform transform4 = base.transform;
					bool flag15 = (object)transform4 == null;
					obj = null;
					rectTransform = null;
					component = this;
					if (flag15)
					{
						break;
					}
					Transform transform5 = transform4.Find("XButton");
					if (transform5 != null)
					{
						bool flag16 = (object)transform5 == null;
						obj = null;
						rectTransform = null;
						component = transform5;
						if (flag16)
						{
							break;
						}
						int siblingIndex3 = transform5.GetSiblingIndex();
						bool flag17 = (object)_root == null;
						obj = null;
						rectTransform = null;
						component = transform5;
						if (flag17)
						{
							break;
						}
						_root.SetSiblingIndex(siblingIndex3);
					}
					nint num9 = (nint)typeof(HStatusPage);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1883 @ rcx_v41 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
					nint num10 = 0;
					RectTransform root2 = _root;
					Rect titleRect = TitleRect;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1885 @ rax_v49 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+1C]");
					nint num11 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1885 @ rax_v49 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+20]");
					Text title = NewText("Title", root2, (float)titleRect, num3, num4, h, size, (Color)num11, TextAnchor.UpperLeft, flag18);
					_title = title;
					nint num12 = (nint)typeof(HStatusPage);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1911 @ rcx_v44 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
					nint num13 = 0;
					num5 = (float)ViewRect;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1912 @ rax_v53 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+2C]");
					num6 = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1912 @ rax_v53 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+30]");
					object obj8 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1912 @ rax_v53 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+34]");
					height = 0f;
					RectTransform root3 = _root;
					Rect viewRect = ViewRect;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1912 @ rax_v53 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+2C]");
					RectTransform rectTransform6 = Place("Viewport", root3, (float)viewRect, 0f, num3, num4);
					bool flag19 = (object)rectTransform6 == null;
					obj = _root;
					rectTransform = _root;
					component = (Component)(object)"Viewport";
					if (flag19)
					{
						break;
					}
					GameObject gameObject2 = rectTransform6.gameObject;
					bool flag20 = (object)gameObject2 == null;
					obj = null;
					rectTransform = _root;
					component = rectTransform6;
					if (flag20)
					{
						break;
					}
					Image image2 = gameObject2.AddComponent<Image>();
					bool flag21 = (object)image2 == null;
					obj = (UnityEngine.Object)0;
					rectTransform = _root;
					component = (Component)(object)gameObject2;
					if (flag21)
					{
						break;
					}
					nint num14 = (nint)image2;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
					height = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1926 @ r8_v21 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
					rectTransform5 = (RectTransform)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1926 @ r8_v21 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
					rectTransform = (RectTransform)0;
					image2.color = (Color)(&color);
					GameObject gameObject3 = rectTransform6.gameObject;
					bool flag22 = (object)gameObject3 == null;
					obj = null;
					component = rectTransform6;
					if (flag22)
					{
						break;
					}
					RectMask2D rectMask2D = gameObject3.AddComponent<RectMask2D>();
					Type[] array = new Type[1];
					Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					bool flag23 = array == null;
					obj = null;
					component = (Component)(object)typeof(RectTransform);
					if (flag23)
					{
						break;
					}
					if ((object)typeFromHandle != null)
					{
						nint num15 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1965 @ rdx_v100 (Il2CppClass<System.Type[]>)+40]");
						object obj9 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag24 = obj10 == null;
						Type type2 = typeFromHandle;
						if (flag24)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw type3;
						}
					}
					array[0] = typeFromHandle;
					GameObject gameObject4 = new GameObject("Content", array);
					bool flag25 = (object)gameObject4 == null;
					rectTransform5 = null;
					obj = (UnityEngine.Object)(object)"Content";
					rectTransform = (RectTransform)(object)array;
					component = (Component)(object)gameObject4;
					if (flag25)
					{
						break;
					}
					Transform transform6 = gameObject4.transform;
					if ((object)transform6 == null)
					{
						_content = null;
						obj = null;
						goto IL_0a29;
					}
					bool flag26 = (object)transform6.GetType() != typeof(RectTransform);
					Transform transform7 = null;
					if (!flag26)
					{
						transform7 = transform6;
					}
					bool flag27 = (object)transform7 == null;
					rectTransform5 = null;
					nint num16 = (nint)typeof(RectTransform);
					rectTransform = (RectTransform)(object)array;
					if (!flag27)
					{
						_content = (RectTransform)transform7;
						bool flag28 = (object)transform6.GetType() != typeof(RectTransform);
						obj = null;
						if (!flag28)
						{
							obj = transform6;
						}
						bool flag29 = (object)obj == null;
						rectTransform5 = null;
						rectTransform = (RectTransform)(object)array;
						nint num17 = (nint)typeof(RectTransform);
						if (!flag29)
						{
							goto IL_0a29;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						num16 = num17;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
					throw new IndexOutOfRangeException();
					IL_0a29:
					bool flag30 = (object)_content == null;
					rectTransform5 = null;
					rectTransform = (RectTransform)(object)array;
					component = _content;
					if (flag30)
					{
						break;
					}
					_content.SetParent(rectTransform6, worldPositionStays: false);
					bool flag31 = (object)_content == null;
					rectTransform5 = null;
					obj = rectTransform6;
					rectTransform = null;
					component = _content;
					if (flag31)
					{
						break;
					}
					_content.anchorMin = (Vector2)flag18;
					bool flag32 = (object)_content == null;
					rectTransform5 = null;
					height = (flag18 ? 1 : 0);
					obj = (UnityEngine.Object)flag18;
					rectTransform = null;
					component = _content;
					if (flag32)
					{
						break;
					}
					_content.anchorMax = (Vector2)flag18;
					bool flag33 = (object)_content == null;
					rectTransform5 = null;
					height = (flag18 ? 1 : 0);
					obj = (UnityEngine.Object)flag18;
					rectTransform = null;
					component = _content;
					if (flag33)
					{
						break;
					}
					_content.pivot = (Vector2)flag18;
					component = _content;
					nint num18 = (nint)typeof(Vector2);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v575 @ rax_v74 (Il2CppClass<UnityEngine.Vector2>)+B8]");
					nint num19 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v497 @ rdx_v54 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
					obj8 = 0;
					bool flag34 = (object)_content == null;
					rectTransform5 = null;
					height = (flag18 ? 1 : 0);
					obj = (UnityEngine.Object)num19;
					rectTransform = null;
					if (flag34)
					{
						break;
					}
					_content.anchoredPosition = (Vector2)flag18;
					nint num20 = (nint)typeof(HStatusPage);
					rectTransform5 = _content;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v598 @ rcx_v67 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
					nint num21 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v547 @ rax_v76 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+30]");
					height = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v547 @ rax_v76 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+34]");
					obj8 = 0;
					bool flag35 = (object)_content == null;
					obj = (UnityEngine.Object)flag18;
					rectTransform = null;
					component = (Component)(object)typeof(HStatusPage);
					if (flag35)
					{
						break;
					}
					_content.sizeDelta = (Vector2)flag18;
					GameObject gameObject5 = rectTransform6.gameObject;
					bool flag36 = (object)gameObject5 == null;
					height = (flag18 ? 1 : 0);
					obj = null;
					rectTransform = null;
					component = rectTransform6;
					if (flag36)
					{
						break;
					}
					ScrollRect scrollRect = (_scroll = gameObject5.AddComponent<ScrollRect>());
					component = _scroll;
					bool flag37 = (object)_scroll == null;
					height = (flag18 ? 1 : 0);
					obj = scrollRect;
					rectTransform = null;
					if (flag37)
					{
						break;
					}
					obj = _content;
					_ = _content;
					bool flag38 = (object)_scroll == null;
					height = (flag18 ? 1 : 0);
					rectTransform = null;
					component = _scroll;
					if (flag38)
					{
						break;
					}
					_scroll.viewport = rectTransform6;
					ScrollRect scroll = _scroll;
					bool flag39 = (object)_scroll == null;
					height = (flag18 ? 1 : 0);
					obj = rectTransform6;
					rectTransform = null;
					component = _scroll;
					if (flag39)
					{
						break;
					}
					scroll.m_Horizontal = false;
					ScrollRect scroll2 = _scroll;
					bool flag40 = (object)_scroll == null;
					height = (flag18 ? 1 : 0);
					obj = rectTransform6;
					rectTransform = null;
					component = _scroll;
					if (flag40)
					{
						break;
					}
					scroll2.m_Vertical = true;
					ScrollRect scroll3 = _scroll;
					bool flag41 = (object)_scroll == null;
					height = (flag18 ? 1 : 0);
					obj = rectTransform6;
					rectTransform = null;
					component = _scroll;
					if (flag41)
					{
						break;
					}
					scroll3.m_MovementType = ScrollRect.MovementType.Clamped;
					ScrollRect scroll4 = _scroll;
					bool flag42 = (object)_scroll == null;
					height = (flag18 ? 1 : 0);
					obj = rectTransform6;
					rectTransform = null;
					component = _scroll;
					if (flag42)
					{
						break;
					}
					scroll4.m_ScrollSensitivity = 40f;
					nint num22 = (nint)typeof(HStatusPage);
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2067 @ rcx_v75 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
					nint num23 = 0;
					num5 = (float)BarRect;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2068 @ rax_v87 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+3C]");
					num6 = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2068 @ rax_v87 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+40]");
					obj8 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2068 @ rax_v87 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+44]");
					height = 0f;
					RectTransform root4 = _root;
					Rect barRect = BarRect;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2068 @ rax_v87 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+3C]");
					RectTransform rectTransform7 = Place("Scrollbar", root4, (float)barRect, 0f, num3, num4);
					bool flag43 = (object)rectTransform7 == null;
					obj = _root;
					rectTransform = null;
					component = (Component)(object)"Scrollbar";
					if (flag43)
					{
						break;
					}
					GameObject gameObject6 = rectTransform7.gameObject;
					bool flag44 = (object)gameObject6 == null;
					obj = null;
					rectTransform = null;
					component = rectTransform7;
					if (flag44)
					{
						break;
					}
					Image image3 = gameObject6.AddComponent<Image>();
					bool flag45 = (object)image3 == null;
					obj = (UnityEngine.Object)0;
					rectTransform = null;
					component = (Component)(object)gameObject6;
					if (flag45)
					{
						break;
					}
					nint num24 = (nint)image3;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
					height = 0f;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2069 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
					rectTransform5 = (RectTransform)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2069 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
					rectTransform = (RectTransform)0;
					image3.color = (Color)(&num25);
					GameObject gameObject7 = rectTransform7.gameObject;
					bool flag46 = (object)gameObject7 == null;
					obj = null;
					component = rectTransform7;
					if (flag46)
					{
						break;
					}
					Scrollbar scrollbar = gameObject7.AddComponent<Scrollbar>();
					Type[] array2 = new Type[1];
					Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					bool flag47 = array2 == null;
					obj = null;
					component = (Component)(object)typeof(RectTransform);
					if (flag47)
					{
						break;
					}
					if ((object)typeFromHandle2 != null)
					{
						nint num26 = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2089 @ rdx_v94 (Il2CppClass<System.Type[]>)+40]");
						object obj11 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag48 = obj12 == null;
						Type type4 = typeFromHandle2;
						if (flag48)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw type5;
						}
					}
					array2[0] = typeFromHandle2;
					GameObject gameObject8 = new GameObject("Sliding Area", array2);
					bool flag49 = (object)gameObject8 == null;
					rectTransform5 = null;
					obj = (UnityEngine.Object)(object)"Sliding Area";
					rectTransform = (RectTransform)(object)array2;
					component = (Component)(object)gameObject8;
					if (flag49)
					{
						break;
					}
					RectTransform component2 = gameObject8.GetComponent<RectTransform>();
					bool flag50 = (object)component2 == null;
					rectTransform5 = null;
					obj = (UnityEngine.Object)0;
					rectTransform = (RectTransform)(object)array2;
					component = (Component)(object)gameObject8;
					if (flag50)
					{
						break;
					}
					component2.SetParent(rectTransform7, worldPositionStays: false);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804D2EA0");
					Type[] array3 = new Type[1];
					Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
					bool flag51 = array3 == null;
					rectTransform5 = null;
					obj = null;
					rectTransform = null;
					component = (Component)(object)typeof(RectTransform);
					if (flag51)
					{
						break;
					}
					if ((object)typeFromHandle3 != null)
					{
						nint num27 = (nint)array3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2123 @ rdx_v92 (Il2CppClass<System.Type[]>)+40]");
						object obj13 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag52 = obj14 == null;
						rectTransform5 = null;
						rectTransform = null;
						Type type6 = typeFromHandle3;
						if (flag52)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							throw intPtr;
						}
					}
					array3[0] = typeFromHandle3;
					GameObject gameObject9 = new GameObject("Handle", array3);
					bool flag53 = (object)gameObject9 == null;
					rectTransform5 = null;
					obj = (UnityEngine.Object)(object)"Handle";
					rectTransform = (RectTransform)(object)array3;
					component = (Component)(object)gameObject9;
					if (flag53)
					{
						break;
					}
					RectTransform component3 = gameObject9.GetComponent<RectTransform>();
					bool flag54 = (object)component3 == null;
					rectTransform5 = null;
					obj = (UnityEngine.Object)0;
					rectTransform = (RectTransform)(object)array3;
					component = (Component)(object)gameObject9;
					if (flag54)
					{
						break;
					}
					component3.SetParent(component2, worldPositionStays: false);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804D2EA0");
					GameObject gameObject10 = component3.gameObject;
					bool flag55 = (object)gameObject10 == null;
					rectTransform5 = null;
					obj = null;
					rectTransform = null;
					component = component3;
					if (flag55)
					{
						break;
					}
					Image image4 = gameObject10.AddComponent<Image>();
					bool flag56 = (object)image4 == null;
					rectTransform5 = null;
					obj = (UnityEngine.Object)0;
					rectTransform = null;
					component = (Component)(object)typeof(HStatusPage);
					if (flag56)
					{
						break;
					}
					nint num28 = (nint)image4;
					height = (float)Pink;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2146 @ r8_v37 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
					rectTransform5 = (RectTransform)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2146 @ r8_v37 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
					rectTransform = (RectTransform)0;
					image4.color = (Color)(&num29);
					bool flag57 = (object)scrollbar == null;
					obj = (UnityEngine.Object)(&num29);
					component = image4;
					if (flag57)
					{
						break;
					}
					scrollbar.handleRect = component3;
					scrollbar.targetGraphic = image4;
					scrollbar.direction = Scrollbar.Direction.BottomToTop;
					bool flag58 = (object)_scroll == null;
					obj = (UnityEngine.Object)2;
					rectTransform = null;
					component = _scroll;
					if (flag58)
					{
						break;
					}
					_scroll.verticalScrollbar = scrollbar;
					bool flag59 = (object)_scroll == null;
					obj = scrollbar;
					rectTransform = null;
					component = _scroll;
					if (flag59)
					{
						break;
					}
					_scroll.verticalScrollbarVisibility = ScrollRect.ScrollbarVisibility.AutoHide;
					return;
				}
			}
			goto IL_14ec;
		}

		private RectTransform NewRoot(string name)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_005a: Expected I, but got Obj
			//IL_008b: Expected Obj, but got I
			//IL_01d2: Expected I, but got Obj
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			if (array != null)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v135 @ rdx_v22 (Il2CppClass<System.Type[]>)+40]");
					nint num2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag = obj == null;
					IntPtr intPtr = default;
					Type[] array2 = (Type[])(nint)intPtr;
					Type type = typeFromHandle;
					if (flag)
					{
						goto IL_0200;
					}
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				if ((object)gameObject != null)
				{
					Transform transform = gameObject.transform;
					if ((object)transform != null)
					{
						bool flag2 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag2)
						{
							transform2 = transform;
						}
						if ((object)transform2 != null)
						{
							Transform parent = base.transform;
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).sizeDelta = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							return (RectTransform)transform2;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						Type[] array2 = array;
						nint num2 = (nint)typeof(RectTransform);
						Type type = (Type)(object)transform;
						goto IL_0200;
					}
					Transform transform3 = base.transform;
				}
			}
			return (RectTransform)(object)new NullReferenceException();
			IL_0200:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
			object obj2 = default;
			throw obj2;
		}

		public void Refresh()
		{
			//IL_003d: Expected Obj, but got I
			//IL_009b: Expected Obj, but got I
			//IL_00b6: Expected Obj, but got I
			//IL_01c2: Expected Obj, but got I4
			//IL_01cb: Expected Obj, but got I4
			//IL_062f: Expected Obj, but got I
			//IL_03ae: Expected I, but got Obj
			//IL_0315: Unknown result type (might be due to invalid IL or missing references)
			//IL_031a: Expected Obj, but got Unknown
			//IL_0464: Expected Obj, but got I
			//IL_06c7: Expected I, but got Obj
			//IL_0275: Expected Obj, but got I4
			//IL_0293: Unknown result type (might be due to invalid IL or missing references)
			//IL_0298: Expected I4, but got Unknown
			//IL_06ec: Invalid comparison between F4 and I
			//IL_04b6: Expected Obj, but got I
			_dirty = false;
			int language = UIText.Language;
			_lang = language;
			UnityEngine.Object instance = DataManager.instance;
			if (!(DataManager.instance != null))
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ rbx_v1 (UnityEngine.Object)+28]");
			PlayerData playerData = (PlayerData)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ rbx_v1 (UnityEngine.Object)+28]");
			if ((nint)0 == 0 || !(_root != null))
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ rbx_v1 (UnityEngine.Object)+28]");
			HStatus.Ensure((PlayerData)0);
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804EC260");
			object obj = default;
			if (obj != null)
			{
				goto IL_0105;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ rbx_v1 (UnityEngine.Object)+28]");
			HStatus.Ensure((PlayerData)0);
			int num = playerData.hsSecurity;
			if (playerData.hsSecurity >= 1)
			{
				if (num > 4)
				{
					goto IL_0105;
				}
			}
			else
			{
				num = 1;
			}
			goto IL_05ef;
			IL_0105:
			num = 4;
			goto IL_05ef;
			IL_06a9:
			float num3;
			float num2 = num3 + 20f;
			nint num4 = (nint)typeof(HStatusPage);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v310 @ rcx_v41 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
			nint num5 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v297 @ rax_v43 (Il2CppStaticFields<WRMY.Lobby.HStatusPage>)+34]");
			if (num2 > 0f)
			{
				Vector2 vector = default;
				_content.sizeDelta = vector;
				_content.anchoredPosition = vector;
				if (_scroll != null)
				{
					_scroll.verticalNormalizedPosition = 1f;
				}
				return;
			}
			// tam12 IL evidence: RVA 0x177244 Refresh, false path of `num2 > 0f`
			// (IL_06a9..06f6) ends at the Cpp2IL 'non empty stack (-58)' stub with
			// no ret; the true path branches to IL_0593 ret. The false path returns
			// here instead of falling into IL_05ef (reached by the earlier
			// goto IL_0105 / goto IL_05ef branches).
			return;
			IL_05ef:
			Font currentFont = DataManager.instance.GetCurrentFont();
			if (currentFont != null)
			{
				_font = currentFont;
			}
			if (_font != null)
			{
				_title.font = _font;
			}
			string text = UIText.Get("hs.title");
			_title.text = text;
			Image[] censors = _censors;
			object obj2 = 0;
			object obj3 = 0;
			while ((nint)obj3 < censors.Length)
			{
				Image[] censors2 = _censors;
				if (censors2[obj2] != null)
				{
					Image[] censors3 = _censors;
					GameObject gameObject = censors3[obj2].gameObject;
					int[] censorGroup = CensorGroup;
					object obj4 = num - censorGroup[obj2];
					int num6 = num ^ censorGroup[obj2];
					int num7 = num ^ obj4;
					int num8 = num6 & num7;
					bool flag = num8 < 0;
					bool flag2 = (nint)obj4 < 0;
					bool flag3 = obj4 == null;
					bool flag4 = flag2 != flag;
					bool active = flag4 | flag3;
					gameObject.SetActive(active);
				}
				censors = _censors;
				obj2++;
				obj3 = obj2;
			}
			bool flag5 = (nint)_content < 0;
			int childCount = _content.childCount;
			int num9 = childCount - 1;
			if (!flag5)
			{
				do
				{
					Transform child = _content.GetChild(num9);
					GameObject obj5 = child.gameObject;
					nint num10 = (nint)typeof(UnityEngine.Object);
					UnityEngine.Object.Destroy(obj5);
					num9--;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v952 @ rcx_v31 (Il2CppClass<UnityEngine.Object>)+E4]");
				}
				while ((nint)0 >= (nint)0);
			}
			string text3;
			if (string.IsNullOrEmpty(playerData.playerName))
			{
				string text2 = UIText.Get("sens.name_fallback");
				text3 = text2;
			}
			else
			{
				text3 = playerData.playerName;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ rbx_v1 (UnityEngine.Object)+28]");
			bool allParts = default;
			float y = SectionBody((PlayerData)0, 14f, text3, allParts);
			float num11 = Divider(y);
			float num13;
			if (num >= 3)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ rbx_v1 (UnityEngine.Object)+28]");
				float y2 = SectionKiss((PlayerData)0, num11, text3);
				float num12 = Divider(y2);
				bool flag6 = num < 4;
				num13 = num12;
				if (!flag6)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ rbx_v1 (UnityEngine.Object)+28]");
					float num14 = SectionMasturbation((PlayerData)0, num12);
					num3 = num14;
					goto IL_06a9;
				}
			}
			else
			{
				float num15 = Header(2, num11);
				float y3 = num11 + 56f;
				float num16 = AccessDenied(y3);
				float y4 = num16 + 6f;
				float num17 = Divider(y4);
				num13 = num17;
			}
			float num18 = Header(3, num13);
			float y5 = num13 + 56f;
			float num19 = AccessDenied(y5);
			num3 = num19 + 6f;
			goto IL_06a9;
		}

		private float Header(int level, float y, bool open = false)
		{
			//IL_00d6: Expected I4, but got F4
			//IL_00d6: Expected I4, but got F4
			//IL_00d6: Expected VT, but got F4
			//IL_0102: Expected I4, but got F4
			int num = default;
			string text = num.ToString();
			string text2;
			if (open)
			{
				bool flag = num > 1;
				text2 = ".open";
				if (flag)
				{
					goto IL_0069;
				}
			}
			text2 = "";
			goto IL_0069;
			IL_0069:
			string key = "hs.level." + text + text2;
			string text3 = num.ToString();
			string text4 = "Header" + text3;
			float num2 = default;
			float w = default;
			float h = default;
			int size = default;
			Text t = NewText(text4, _content, 6f, num2, w, h, size, (Color)y, (TextAnchor)668, bold: true);
			string text5 = UIText.Get(key);
			Fit(t, text5, 27, 18, (byte)(int)num2 != 0);
			return y;
		}

		private void Col(string key, float cx, float w, float y)
		{
			//IL_0070: Expected I4, but got F4
			//IL_0070: Expected I4, but got F4
			//IL_009c: Expected I4, but got F4
			float num = w * 0.5f;
			float x = cx - num;
			float y2 = default;
			float num2 = default;
			float h = default;
			int size = default;
			Color color = default;
			Text t = NewText("Col", _content, x, y2, num2, h, size, color, (TextAnchor)w, bold: true);
			string text = UIText.Get(key);
			Fit(t, text, 22, 13, (byte)(int)num2 != 0);
		}

		private void Label(string key, float y, float h)
		{
			//IL_0052: Expected I4, but got F4
			//IL_0052: Expected I4, but got F4
			//IL_0052: Expected VT, but got F4
			//IL_007e: Expected I4, but got F4
			float num = default;
			float w = default;
			float h2 = default;
			int size = default;
			Text t = NewText("Label", _content, 0f, num, w, h2, size, (Color)y, (TextAnchor)158, (byte)(int)h != 0);
			string text = UIText.Get(key);
			Fit(t, text, 26, 13, (byte)(int)num != 0);
		}

		private void Cell(string text, float cx, float w, float y, float h, int size, int min)
		{
			//IL_0073: Expected I4, but got F4
			//IL_0090: Expected I4, but got F4
			float num = w * 0.5f;
			float x = cx - num;
			float y2 = default;
			float num2 = default;
			float h2 = default;
			int size2 = default;
			Color color = default;
			bool bold = default;
			Text t = NewText("Cell", _content, x, y2, num2, h2, size2, color, (TextAnchor)w, bold);
			int max = default;
			int min2 = default;
			Fit(t, text, max, min2, (byte)(int)num2 != 0);
		}

		private unsafe float Divider(float y)
		{
			//IL_0060: Expected VT, but got Ref
			float num = y + 18f;
			float w = default;
			float h = default;
			RectTransform rectTransform = Place("Divider", _content, 18f, num, w, h);
			GameObject gameObject = rectTransform.gameObject;
			Image image = gameObject.AddComponent<Image>();
			object obj = default;
			image.color = (Color)(&obj);
			image.raycastTarget = false;
			float num2 = num + 3f;
			return num2 + 18f;
		}

		private float Locked(int level, float y)
		{
			float num = Header(level, y);
			float y2 = y + 56f;
			float num2 = AccessDenied(y2);
			return num2 + 6f;
		}

		private float AccessDenied(float y)
		{
			Sprite sprite = Resources.Load<Sprite>("HStatus/AccessDenied403");
			if (sprite != null)
			{
				Rect rect = sprite.rect;
				Rect rect2 = sprite.rect;
				Rect rect3 = sprite.rect;
				object obj = default;
				float num = (float)obj * 0.5f;
				float num2 = rect.m_Width * 0.5f;
				float x = num - num2;
				float w = default;
				float h = default;
				RectTransform rectTransform = Place("AccessDenied", _content, x, y, w, h);
				GameObject gameObject = rectTransform.gameObject;
				Image image = gameObject.AddComponent<Image>();
				image.sprite = sprite;
				image.raycastTarget = false;
				return sprite.rect.m_Height + y;
			}
			Debug.LogWarning("[HStatusPage] Missing Resources/HStatus/AccessDenied403.png");
			return y + 289f;
		}

		private float SectionBody(PlayerData p, float y, string name, bool allParts)
		{
			//IL_0053: Expected Obj, but got I4
			//IL_050c: Expected F4, but got I4
			//IL_0045: Expected Obj, but got I4
			//IL_010b: Invalid comparison between F4 and Obj
			//IL_03fa: Unknown result type (might be due to invalid IL or missing references)
			//IL_03ff: Expected Obj, but got Unknown
			//IL_0350: Expected Obj, but got F4
			//IL_0350: Expected I4, but got F4
			float num = Header(1, y);
			float num2 = default;
			Col("hs.col.total", 203f, 150f, num2);
			float num3 = y + 50f;
			Col("hs.col.recent", 478f, 300f, num2);
			object obj = default;
			object obj2;
			if (obj == null)
			{
				obj2 = 3;
			}
			else
			{
				string[] partKeys = HStatus.PartKeys;
				if (HStatus.PartKeys == null)
				{
					goto IL_0471;
				}
				obj2 = partKeys.Length;
			}
			float num4 = 0f;
			float num6 = default;
			int size = default;
			int min = default;
			object obj4 = default;
			while (true)
			{
				string[] partKeys2 = HStatus.PartKeys;
				if (HStatus.PartKeys == null)
				{
					break;
				}
				if (num4 < (float)partKeys2.Length)
				{
					num3 = y + 92f;
					float num5 = num4 * 64f;
					float y2 = num5 + num3;
					string[] partKeys3 = HStatus.PartKeys;
					if (HStatus.PartKeys == null)
					{
						break;
					}
					if (num4 < (float)partKeys3.Length)
					{
						string key = "hs.part." + partKeys3[num4];
						Label(key, y2, 64f);
						if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num4) >= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2))
						{
							goto IL_0381;
						}
						if (p == null)
						{
							break;
						}
						int[] hsTouchCount = p.hsTouchCount;
						if (p.hsTouchCount == null)
						{
							break;
						}
						if (num4 < (float)hsTouchCount.Length)
						{
							string text = Times(hsTouchCount[num4]);
							Cell(text, 203f, 140f, num2, num6, size, min);
							string[] hsTouchWhat = p.hsTouchWhat;
							if (p.hsTouchWhat == null)
							{
								break;
							}
							if (num4 < (float)hsTouchWhat.Length)
							{
								int[] hsTouchYear = p.hsTouchYear;
								if (p.hsTouchYear == null)
								{
									break;
								}
								if (num4 < (float)hsTouchYear.Length)
								{
									int[] hsTouchMonth = p.hsTouchMonth;
									if (p.hsTouchMonth == null)
									{
										break;
									}
									if (num4 < (float)hsTouchMonth.Length)
									{
										int[] hsTouchDay = p.hsTouchDay;
										if (p.hsTouchDay == null)
										{
											break;
										}
										if (num4 < (float)hsTouchDay.Length)
										{
											string text2 = Recent(p, hsTouchWhat[num4], hsTouchYear[num4], hsTouchMonth[num4], (int)num2, (string)num6);
											Cell(text2, 478f, 384f, num2, num6, size, min);
											goto IL_0381;
										}
									}
								}
							}
						}
					}
					throw new IndexOutOfRangeException();
				}
				string[] partKeys4 = HStatus.PartKeys;
				if (HStatus.PartKeys == null)
				{
					break;
				}
				if ((nint)obj2 < partKeys4.Length)
				{
					num3 = y + 92f;
					float num7 = (float)obj2 * 64f;
					float y3 = num7 + num3;
					string[] partKeys5 = HStatus.PartKeys;
					if (HStatus.PartKeys == null)
					{
						break;
					}
					object obj3 = partKeys5.Length - obj2;
					float w = (float)obj4 - 158f;
					num3 = (float)obj3 * 64f;
					AccessDeniedIn(158f, y3, w, num2);
				}
				string[] partKeys6 = HStatus.PartKeys;
				if (HStatus.PartKeys == null)
				{
					break;
				}
				float num8 = y + 92f;
				float num9 = (float)partKeys6.Length * 64f;
				return num9 + num8;
				IL_0381:
				num4++;
			}
			goto IL_0471;
			IL_0471:
			throw new NullReferenceException();
		}

		private void AccessDeniedIn(float x, float y, float w, float h)
		{
			//IL_0075: Unknown result type (might be due to invalid IL or missing references)
			//IL_007a: Expected Obj, but got Unknown
			//IL_009b: Expected F4, but got I4
			//IL_00bf: Expected F4, but got Obj
			//IL_0181: Expected Obj, but got I4
			//IL_00f0: Expected Obj, but got F4
			//IL_010d: Expected Obj, but got I4
			//IL_011f: Expected Obj, but got F4
			//IL_013e: Invalid comparison between Obj and F4
			//IL_02c6: Unknown result type (might be due to invalid IL or missing references)
			//IL_02cb: Expected Obj, but got Unknown
			//IL_0166: Expected Obj, but got F4
			Sprite sprite = Resources.Load<Sprite>("HStatus/AccessDenied403");
			if (sprite != null)
			{
				Rect rect = sprite.rect;
				object obj = default;
				float num = w / (float)obj;
				object obj3 = default;
				object obj2 = obj3 / sprite.rect.m_Height;
				float[] array = new float[3]
				{
					1.0653532E+09f,
					num,
					(float)obj2
				};
				object obj6;
				if (array.Length != 0)
				{
					object obj4 = array[0];
					bool flag = 1 >= array.Length;
					object obj5 = 1;
					obj6 = array[0];
					if (!flag)
					{
						do
						{
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)array[obj5]))
							{
								obj4 = array[obj5];
							}
							obj5++;
						}
						while ((nint)obj5 < array.Length);
						obj6 = obj4;
					}
				}
				else
				{
					obj6 = 0;
				}
				float num2 = sprite.rect.m_Width * (float)obj6;
				float num3 = sprite.rect.m_Height * (float)obj6;
				float num4 = (float)obj3 - num3;
				float num5 = w - num2;
				float num6 = num4 * 0.5f;
				float num7 = num5 * 0.5f;
				float y2 = num6 + y;
				float x2 = num7 + x;
				float w2 = default;
				float h2 = default;
				RectTransform rectTransform = Place("AccessDenied", _content, x2, y2, w2, h2);
				GameObject gameObject = rectTransform.gameObject;
				Image image = gameObject.AddComponent<Image>();
				image.sprite = sprite;
				image.raycastTarget = false;
			}
			else
			{
				Debug.LogWarning("[HStatusPage] Missing Resources/HStatus/AccessDenied403.png");
			}
		}

		private float SectionKiss(PlayerData p, float y, string name)
		{
			//IL_00ea: Expected I4, but got F4
			//IL_012c: Expected F4, but got Obj
			//IL_012c: Expected Obj, but got F4
			//IL_015d: Expected I4, but got F4
			//IL_018d: Expected I4, but got F4
			//IL_01c7: Expected F4, but got Obj
			//IL_01c7: Expected Obj, but got F4
			float num = Header(2, y, open: true);
			float num2 = default;
			Col("hs.col.first", 238f, 170f, num2);
			Col("hs.col.recent", 423f, 170f, num2);
			Col("hs.col.total", 598f, 130f, num2);
			string arg = When(p, p.hsKissYear, 2, 14);
			string text2;
			if (p.hsKissCount > 0)
			{
				string format = UIText.Get("hs.kiss.member");
				string text = string.Format(format, arg);
				text2 = text;
			}
			else
			{
				text2 = "-";
			}
			string recent;
			string text4 = default;
			if (string.IsNullOrEmpty(p.hsKissRecentWhat))
			{
				recent = text2;
			}
			else
			{
				string text3 = KissBy(p, p.hsKissRecentWhat, p.hsKissRecentYear, p.hsKissRecentMonth, (int)num2, text4);
				recent = text3;
			}
			string text5 = Times(p.hsKissCount);
			float h = default;
			Row3("hs.kiss", text2, recent, (string)num2, (float)text4, h);
			string first = KissBy(p, p.hsDeepKissFirstWhat, p.hsDeepKissFirstYear, p.hsDeepKissFirstMonth, (int)num2, text4);
			string recent2 = KissBy(p, p.hsDeepKissRecentWhat, p.hsDeepKissRecentYear, p.hsDeepKissRecentMonth, (int)num2, text4);
			string text6 = Times(p.hsDeepKissCount);
			Row3("hs.deepkiss", first, recent2, (string)num2, (float)text4, h);
			float num3 = y + 92f;
			return num3 + 152f;
		}

		private static string KissBy(PlayerData p, string what, int year, int month, int day, string name)
		{
			//IL_0013: Expected Obj, but got I4
			if (!string.IsNullOrEmpty(what))
			{
				object obj = month - 1;
				if ((nint)obj <= 11)
				{
					string key = "hs.kiss.by." + what;
					string format = UIText.Get(key);
					int day2 = default;
					string arg = When(p, year, month, day2);
					object arg2 = default;
					return string.Format(format, arg, arg2);
				}
			}
			return "-";
		}

		private void Row3(string labelKey, string first, string recent, string total, float top, float h)
		{
			float y = default;
			float h2 = default;
			Label(labelKey, y, h2);
			float y2 = default;
			float h3 = default;
			int size = default;
			int min = default;
			Cell(first, 238f, 176f, y2, h3, size, min);
			Cell(recent, 423f, 176f, y2, h3, size, min);
			string text = default;
			Cell(text, 598f, 130f, y2, h3, size, min);
		}

		private float SectionMasturbation(PlayerData p, float y)
		{
			//IL_0147: Expected Obj, but got I4
			//IL_0150: Expected Obj, but got I4
			//IL_0283: Unknown result type (might be due to invalid IL or missing references)
			//IL_0288: Expected Obj, but got Unknown
			float num = Header(3, y, open: true);
			float y2 = default;
			Col("hs.col.count", 238f, 180f, y2);
			Col("hs.col.recent", 478f, 300f, y2);
			string[] array = new string[4] { "hs.mast.nipple", "hs.mast.clit", "hs.mast.insert", "hs.mast.anal" };
			int[] array2 = new int[4] { p.nippleMasturbationCount, p.clitMasturbationCount, p.insertMasturbationCount, p.analMasturbationCount };
			string[] array3 = new string[4] { "hs.mast.recent.two_years_ago", "hs.mast.recent.last_year", null, null };
			object obj = 0;
			object obj2 = 0;
			float num2;
			float h = default;
			int size = default;
			int min = default;
			while (true)
			{
				num2 = y + 92f;
				if ((nint)obj2 >= array.Length)
				{
					break;
				}
				float num3 = (float)obj * 62f;
				float y3 = num3 + num2;
				Label(array[obj], y3, 62f);
				string text = Times(array2[obj]);
				Cell(text, 238f, 160f, y2, h, size, min);
				string text2 = ((array2[obj] <= 0 || array3[obj] == null) ? "-" : UIText.Get(array3[obj]));
				Cell(text2, 478f, 384f, y2, h, size, min);
				obj++;
				obj2 = obj;
			}
			float num4 = (float)array.Length * 62f;
			return num4 + num2;
		}

		public static string Times(int n)
		{
			int language = UIText.Language;
			float num2 = default;
			if (language != 1)
			{
				string format;
				string arg = default;
				if (n < 10000)
				{
					string text = UIText.Get("hs.times");
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					format = text;
				}
				else
				{
					string text2 = UIText.Get("hs.times_10k");
					float num = (float)n / 1000f;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
					CultureInfo invariantCulture = CultureInfo.InvariantCulture;
					arg = num2.ToString("0.#", invariantCulture);
					format = text2;
				}
				return string.Format(format, arg);
			}
			if (n >= 10000)
			{
				float num3 = (float)n / 100f;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1F0C");
				CultureInfo invariantCulture2 = CultureInfo.InvariantCulture;
				string text3 = num2.ToString("0.#", invariantCulture2);
				return text3 + "k";
			}
			CultureInfo invariantCulture3 = CultureInfo.InvariantCulture;
			int num4 = default;
			return num4.ToString("N0", invariantCulture3);
		}

		private static string Recent(PlayerData p, string what, int year, int month, int day, string name)
		{
			//IL_0013: Expected Obj, but got I4
			if (!string.IsNullOrEmpty(what))
			{
				object obj = month - 1;
				if ((nint)obj <= 11)
				{
					string key = "hs.recent." + what;
					string format = UIText.Get(key);
					int day2 = default;
					string arg = When(p, year, month, day2);
					object arg2 = default;
					return string.Format(format, arg, arg2);
				}
			}
			return "-";
		}

		private static string When(PlayerData p, int year, int month, int day)
		{
			//IL_0045: Expected Obj, but got I4
			//IL_004e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0053: Expected Obj, but got Unknown
			//IL_005c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0061: Expected Obj, but got Unknown
			//IL_00cf: Expected Obj, but got I4
			//IL_00d7: Unknown result type (might be due to invalid IL or missing references)
			//IL_00dc: Expected Obj, but got Unknown
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6ED6]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (p != null)
			{
				object obj = p.currentYear - year;
				object obj2 = obj - 1;
				object obj3 = obj ^ 1;
				object obj4 = obj ^ obj2;
				object obj5 = obj3 & obj4;
				bool flag = (nint)obj5 < 0;
				bool flag2 = (nint)obj2 < 0;
				bool flag3 = (nint)obj == 1;
				if (!flag3)
				{
					bool flag4 = flag2 == flag;
					object obj6 = !flag3;
					object obj7 = flag4 & obj6;
					if (obj7 == null)
					{
						string format = UIText.Get("ui.date.month_day");
						int num = default;
						string text = num.ToString();
						string key = "ui.month." + text;
						string arg = UIText.Get(key);
						Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
						object arg2 = default;
						return string.Format(format, arg, arg2);
					}
					string format2 = UIText.Get("hs.ago.years");
					Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
					object arg3 = default;
					return string.Format(format2, arg3);
				}
				return UIText.Get("hs.ago.last_year");
			}
			return (string)(object)new NullReferenceException();
		}

		private static RectTransform Place(string name, RectTransform parent, float x, float y, float w, float h)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00ab: Expected Obj, but got I
			//IL_00b3: Expected VT, but got Obj
			//IL_012c: Expected Obj, but got I4
			//IL_013c: Expected VT, but got Obj
			//IL_0177: Expected Obj, but got I4
			//IL_018d: Expected VT, but got Obj
			//IL_02a6: Expected Obj, but got I4
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				string text2 = null;
				if (!flag2)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					goto IL_02ca;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				Type[] array2 = array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					array2 = array;
					obj3 = 0;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag5)
					{
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag6)
						{
							transform2 = transform;
						}
						bool flag7 = (object)transform2 == null;
						array2 = array;
						obj3 = 0;
						text2 = (string)(object)typeof(RectTransform);
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag7)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).sizeDelta = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							return (RectTransform)transform2;
						}
						goto IL_02ca;
					}
				}
			}
			throw new NullReferenceException();
			IL_02ca:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		private static void Stretch(RectTransform rt)
		{
			Vector2 vector = default;
			rt.anchorMin = vector;
			rt.anchorMax = vector;
			rt.offsetMax = vector;
			rt.offsetMin = vector;
		}

		private unsafe Text NewText(string name, RectTransform parent, float x, float y, float w, float h, int size, Color color, TextAnchor align, bool bold)
		{
			//IL_0022: Expected F4, but got I4
			//IL_00d2: Expected VT, but got Ref
			float w2 = default;
			float h2 = default;
			RectTransform rectTransform = Place(name, parent, x, (float)align, w2, h2);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if ((object)text != null)
					{
						text.font = _font;
						int fontSize = default;
						text.fontSize = fontSize;
						FontStyle fontStyle = default;
						text.fontStyle = fontStyle;
						object obj = default;
						text.color = (Color)(&obj);
						TextAnchor alignment = default;
						text.alignment = alignment;
						text.horizontalOverflow = HorizontalWrapMode.Overflow;
						text.verticalOverflow = VerticalWrapMode.Overflow;
						text.supportRichText = false;
						text.raycastTarget = false;
						return text;
					}
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		private static void Fit(Text t, string text, int max, int min, bool wrap)
		{
			//IL_0172: Invalid comparison between F4 and Obj
			t.text = text;
			RectTransform rectTransform = t.rectTransform;
			Rect rect = rectTransform.rect;
			RectTransform rectTransform2 = t.rectTransform;
			Rect rect2 = rectTransform2.rect;
			t.fontSize = max;
			t.horizontalOverflow = HorizontalWrapMode.Overflow;
			float preferredWidth = t.preferredWidth;
			if (!(rect.m_Width < rect2.m_XMin))
			{
				return;
			}
			object obj = default;
			if (obj != null)
			{
				int num = 0;
				int num2 = 0;
				object obj2 = default;
				while (num < text._stringLength)
				{
					char c = text[num2];
					if (c != ' ' && c <= '\u2e7f')
					{
						num2++;
						num = num2;
						continue;
					}
					t.horizontalOverflow = HorizontalWrapMode.Wrap;
					while (true)
					{
						int fontSize = t.fontSize;
						if (fontSize > min)
						{
							float preferredHeight = t.preferredHeight;
							float xMin = rect2.m_XMin;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)xMin) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2))
							{
								int fontSize2 = t.fontSize;
								int fontSize3 = fontSize2 - 1;
								t.fontSize = fontSize3;
								continue;
							}
							break;
						}
						break;
					}
					return;
				}
			}
			while (true)
			{
				int fontSize4 = t.fontSize;
				if (fontSize4 > min)
				{
					float preferredWidth2 = t.preferredWidth;
					if (rect2.m_XMin > rect.m_Width)
					{
						int fontSize5 = t.fontSize;
						int fontSize6 = fontSize5 - 1;
						t.fontSize = fontSize6;
						continue;
					}
					break;
				}
				break;
			}
		}

		private static bool CanWrap(string text)
		{
			//IL_00b4: Expected I4, but got Obj
			if (text != null)
			{
				int num = 0;
				int num2 = 0;
				while (num < text._stringLength)
				{
					char c = text[num2];
					if (c != ' ' && c <= '\u2e7f')
					{
						num2++;
						num = num2;
						continue;
					}
					return true;
				}
				return false;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		public HStatusPage()
		{
			//IL_000f: Expected I4, but got I8
		}

		static HStatusPage()
		{
			//IL_012c: Expected VT, but got I
			//IL_013d: Expected VT, but got I
			//IL_014e: Expected VT, but got I
			//IL_016e: Expected I, but got Obj
			//IL_0188: Expected VT, but got I4
			//IL_019c: Expected I, but got Obj
			//IL_01ba: Expected VT, but got I8
			Vector2[] censorPos = new Vector2[5];
			_ = 1091567616;
			_ = 1122107392;
			_ = 1091567616;
			_ = 1139638272;
			_ = 1091567616;
			_ = 1133707264;
			_ = 1091567616;
			_ = 1144963072;
			_ = 1091567616;
			_ = 1141686272;
			CensorPos = censorPos;
			CensorGroup = new int[5] { 1, 2, 2, 3, 3 };
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F456C0]");
			TitleRect = (Rect)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F456F0]");
			ViewRect = (Rect)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F456E0]");
			BarRect = (Rect)0;
			Color color = default;
			Pink = color;
			Ink = color;
			nint num = (nint)typeof(HStatusPage);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v407 @ rax_v30 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
			nint num2 = 0;
			GlobalXButton = (Vector2)1143549133;
			_ = 1138982912;
			nint num3 = (nint)typeof(HStatusPage);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v255 @ rax_v31 (Il2CppClass<WRMY.Lobby.HStatusPage>)+B8]");
			nint num4 = 0;
			GlobalArin = (Vector2)3283320832L;
			_ = 3263365120L;
		}
	}
}

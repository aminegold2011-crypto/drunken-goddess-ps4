using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace WRMY.Legal
{
	public class BuyFullVersionMenu : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass31_0
		{
			public string url;

			internal void _003CAddLink_003Eb__0()
			{
				Application.OpenURL(url);
			}
		}

		private const string SceneName = "StartMenu";

		private const string DLsiteUrl = "https://www.dlsite.com/maniax/circle/profile/=/maker_id/RG75353.html";

		private const string PatreonShopUrl = "https://www.patreon.com/c/wmgames/shop";

		private static readonly DateTime ReleaseDate;

		private LicenseMenu _license;

		private RectTransform _button;

		private Image _band;

		private Text _label;

		private Text _dday;

		private GameObject _panel;

		private Text _title;

		private Text _body;

		private RectTransform _content;

		private readonly List<GameObject> _links;

		private int _lang;

		private static int Language
		{
			get
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70C1]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				return PlayerPrefs.GetInt("Language", 0);
			}
		}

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
			//IL_0185: Unknown result type (might be due to invalid IL or missing references)
			//IL_018a: Expected Obj, but got Unknown
			//IL_02bc: Expected VT, but got Obj
			//IL_036e: Expected Obj, but got I4
			//IL_041e: Expected Obj, but got I4
			//IL_045a: Expected Obj, but got I4
			//IL_0640: Expected Obj, but got I4
			//IL_0656: Expected I, but got Obj
			//IL_04b6: Expected Obj, but got I4
			//IL_058a: Expected Obj, but got I4
			Scene scene2 = default;
			if (!scene2.IsValid() || !scene2.isLoaded)
			{
				return;
			}
			string text = scene2.name;
			if (!(text == "StartMenu"))
			{
				return;
			}
			LicenseMenu[] array = Resources.FindObjectsOfTypeAll<LicenseMenu>();
			bool flag = array == null;
			Transform transform = null;
			Transform transform2 = null;
			Type[] array2 = null;
			if (!flag)
			{
				object obj = default;
				float screenHeight = default;
				Vector2 anchorMax = default;
				while (true)
				{
					if ((nint)transform2 < array.Length)
					{
						if (array[(object)transform] != null)
						{
							bool flag2 = (object)array[(object)transform] == null;
							array2 = null;
							if (flag2)
							{
								break;
							}
							GameObject gameObject = array[(object)transform].gameObject;
							bool flag3 = (object)gameObject == null;
							array2 = null;
							if (flag3)
							{
								break;
							}
							Scene scene3 = gameObject.scene;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181BBCFA0");
							if (obj == null)
							{
								Transform transform3 = array[(object)transform].transform;
								bool flag4 = (object)transform3 == null;
								array2 = null;
								if (flag4)
								{
									break;
								}
								Transform parent = transform3.parent;
								if (!(parent != null))
								{
									return;
								}
								Transform transform4 = array[(object)transform].transform;
								bool flag5 = (object)transform4 == null;
								array2 = null;
								if (flag5)
								{
									break;
								}
								Transform parent2 = transform4.parent;
								bool flag6 = (object)parent2 == null;
								array2 = null;
								if (flag6)
								{
									break;
								}
								Transform transform5 = parent2.Find("BuyFullVersion");
								if (!(transform5 == null))
								{
									return;
								}
								Type[] array3 = new Type[1];
								Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
								bool flag7 = array3 == null;
								array2 = null;
								if (flag7)
								{
									break;
								}
								if ((object)typeFromHandle != null)
								{
									LicenseMenu[] array4 = Resources.FindObjectsOfTypeAll<LicenseMenu>();
									bool flag8 = array4 == null;
									array2 = null;
									if (flag8)
									{
										LicenseMenu[] array5 = Resources.FindObjectsOfTypeAll<LicenseMenu>();
										throw array5;
									}
								}
								array3[0] = typeFromHandle;
								GameObject gameObject2 = new GameObject("BuyFullVersion", array3);
								bool flag9 = (object)gameObject2 == null;
								object obj2 = 0;
								array2 = array3;
								if (flag9)
								{
									break;
								}
								Transform transform6 = gameObject2.transform;
								bool flag10 = (object)transform6 == null;
								Transform transform7 = null;
								if (!flag10)
								{
									bool flag11 = (object)transform6.GetType() != typeof(RectTransform);
									transform7 = null;
									if (!flag11)
									{
										transform7 = transform6;
									}
									bool flag12 = (object)transform7 == null;
									obj2 = 0;
									array2 = array3;
									nint num = (nint)typeof(RectTransform);
									if (flag12)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
										throw new IndexOutOfRangeException();
									}
								}
								Transform transform8 = array[(object)transform].transform;
								bool flag13 = (object)transform8 == null;
								obj2 = 0;
								array2 = array3;
								if (flag13)
								{
									break;
								}
								Transform parent3 = transform8.parent;
								bool flag14 = (object)transform7 == null;
								obj2 = 0;
								array2 = array3;
								if (flag14)
								{
									break;
								}
								transform7.SetParent(parent3, worldPositionStays: false);
								Transform transform9 = array[(object)transform].transform;
								bool flag15 = (object)transform9 == null;
								obj2 = 0;
								array2 = null;
								if (flag15)
								{
									break;
								}
								int siblingIndex = transform9.GetSiblingIndex();
								int siblingIndex2 = siblingIndex + 1;
								transform7.SetSiblingIndex(siblingIndex2);
								Vector2 mouseClickPosition = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight);
								((RectTransform)transform7).anchorMin = mouseClickPosition;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDEC0");
								((RectTransform)transform7).anchorMax = anchorMax;
								Vector2 offsetMin = (((RectTransform)transform7).offsetMax = ((MousePositionDebug)null).GetMouseClickPosition(screenHeight));
								((RectTransform)transform7).offsetMin = offsetMin;
								BuyFullVersionMenu buyFullVersionMenu = gameObject2.AddComponent<BuyFullVersionMenu>();
								bool flag16 = (object)buyFullVersionMenu == null;
								obj2 = 0;
								array2 = null;
								if (flag16)
								{
									break;
								}
								buyFullVersionMenu.Init(array[(object)transform]);
								return;
							}
						}
						transform = (Transform)(transform + 1);
						transform2 = transform;
						continue;
					}
					Debug.LogWarning("[Buy] LicenseMenu not found in StartMenu.");
					return;
				}
			}
			throw new NullReferenceException();
		}

		private void Init(LicenseMenu license)
		{
			_license = license;
			Transform transform = license.transform;
			Transform parent = transform.parent;
			BuildButton(parent);
			if (license.panel != null)
			{
				Transform parent2 = base.transform;
				GameObject panel = UnityEngine.Object.Instantiate(license.panel, parent2, worldPositionStays: false);
				_panel = panel;
				_panel.name = "Panel";
				_panel.SetActive(value: false);
				Transform transform2 = _panel.transform;
				Transform t = transform2.Find("Outside");
				UnityAction action = Close;
				Listen(t, action);
				Transform transform3 = _panel.transform;
				Transform t2 = transform3.Find("Window/XButton");
				UnityAction action2 = Close;
				Listen(t2, action2);
				Transform transform4 = _panel.transform;
				Transform transform5 = transform4.Find("Window/Title");
				Transform transform6 = _panel.transform;
				Transform transform7 = transform6.Find("Window/Scroll");
				Transform transform8 = _panel.transform;
				Transform transform9 = transform8.Find("Window/Scrollbar");
				Transform transform10 = _panel.transform;
				Transform transform11 = transform10.Find("Window/Scroll/Viewport/Body");
				if (transform5 != null)
				{
					Text component = transform5.GetComponent<Text>();
					_title = component;
				}
				if (transform7 != null)
				{
					ScrollRect component2 = transform7.GetComponent<ScrollRect>();
					if (component2 != null)
					{
						ScrollRect component3 = transform7.GetComponent<ScrollRect>();
						component3.enabled = false;
					}
				}
				if (transform9 != null)
				{
					GameObject gameObject = transform9.gameObject;
					gameObject.SetActive(value: false);
				}
				if (transform11 != null)
				{
					BuildContent(transform11);
				}
			}
			Refresh();
		}

		private unsafe void BuildButton(Transform canvas)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_00ed: Expected I, but got Obj
			//IL_00f6: Expected VT, but got I4
			//IL_0107: Expected VT, but got Obj
			//IL_006d: Expected I, but got Obj
			//IL_007d: Expected Obj, but got I
			//IL_009e: Expected VT, but got Obj
			//IL_0bf1: Expected I, but got Obj
			//IL_0bfa: Expected VT, but got I4
			//IL_0c08: Expected I, but got Obj
			//IL_01ee: Expected I, but got Obj
			//IL_01f7: Expected VT, but got I4
			//IL_0201: Expected VT, but got Obj
			//IL_0c2d: Expected I, but got Obj
			//IL_0c36: Expected VT, but got I4
			//IL_0c44: Expected I, but got Obj
			//IL_0239: Expected I, but got Obj
			//IL_0242: Expected VT, but got I4
			//IL_0254: Expected VT, but got Obj
			//IL_0271: Expected VT, but got F4
			//IL_0280: Expected VT, but got F4
			//IL_029b: Expected I, but got Obj
			//IL_02a4: Expected VT, but got I4
			//IL_02ac: Expected Obj, but got F4
			//IL_02b6: Expected VT, but got Obj
			//IL_02d3: Expected VT, but got F4
			//IL_02ef: Expected I, but got Obj
			//IL_02f8: Expected VT, but got I4
			//IL_0300: Expected Obj, but got F4
			//IL_030a: Expected VT, but got Obj
			//IL_03cb: Expected I, but got Obj
			//IL_03d4: Expected VT, but got I4
			//IL_03e1: Expected VT, but got Obj
			//IL_0487: Expected I, but got Obj
			//IL_06c3: Expected VT, but got I4
			//IL_06c9: Expected Obj, but got I
			//IL_06d1: Expected VT, but got Obj
			//IL_04b8: Expected I, but got Obj
			//IL_06e7: Expected I, but got Obj
			//IL_06f7: Expected F4, but got I
			//IL_0707: Expected VT, but got I
			//IL_0724: Expected VT, but got Ref
			//IL_0746: Expected Obj, but got I
			//IL_074e: Expected VT, but got Obj
			//IL_04e2: Expected I, but got Obj
			//IL_04eb: Expected VT, but got I4
			//IL_04f8: Expected VT, but got Obj
			//IL_0531: Expected I, but got Obj
			//IL_053a: Expected VT, but got I4
			//IL_0547: Expected VT, but got Obj
			//IL_07b5: Expected VT, but got I4
			//IL_07c2: Expected VT, but got Obj
			//IL_05a0: Expected I, but got Obj
			//IL_05a9: Expected VT, but got I4
			//IL_05b6: Expected VT, but got Obj
			//IL_05de: Expected Obj, but got VT
			//IL_0809: Expected VT, but got Obj
			//IL_0821: Expected I, but got Obj
			//IL_082a: Expected VT, but got I4
			//IL_083d: Expected VT, but got Obj
			//IL_0635: Expected I, but got Obj
			//IL_063e: Expected VT, but got I4
			//IL_064b: Expected VT, but got Obj
			//IL_0668: Expected VT, but got F4
			//IL_067d: Expected I, but got Obj
			//IL_08fe: Expected I, but got Obj
			//IL_0907: Expected VT, but got I4
			//IL_0918: Expected VT, but got Obj
			//IL_0870: Expected I, but got Obj
			//IL_0880: Expected Obj, but got I
			//IL_089e: Expected I, but got Obj
			//IL_08a7: Expected VT, but got I4
			//IL_094a: Expected I, but got Obj
			//IL_0953: Expected VT, but got I4
			//IL_0960: Expected VT, but got Obj
			//IL_09a8: Expected VT, but got Obj
			//IL_09fa: Expected I, but got Obj
			//IL_0a0b: Expected VT, but got I4
			//IL_0a4a: Expected VT, but got Obj
			//IL_0a6b: Expected Obj, but got Ref
			//IL_0abd: Expected VT, but got Ref
			//IL_0b1c: Expected VT, but got Ref
			//IL_0b64: Expected VT, but got Ref
			//IL_0b6a: Expected Obj, but got I
			//IL_0b72: Expected VT, but got Obj
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			GameObject gameObject;
			nint num2;
			Color color;
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v489 @ rdx_v68 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag2 = obj == null;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type = default;
						throw type;
					}
				}
				array[0] = typeFromHandle;
				gameObject = new GameObject("BuyFullVersionButton", array);
				bool flag3 = (object)gameObject == null;
				num2 = (nint)array;
				color = (Color)0;
				text = "BuyFullVersionButton";
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag3)
				{
					Transform transform = gameObject.transform;
					if ((object)transform == null)
					{
						_button = null;
						text = null;
						goto IL_01d5;
					}
					bool flag4 = (object)transform.GetType() != typeof(RectTransform);
					Transform transform2 = null;
					if (!flag4)
					{
						transform2 = transform;
					}
					bool flag5 = (object)transform2 == null;
					num2 = (nint)array;
					color = (Color)0;
					nint num3 = (nint)typeof(RectTransform);
					if (!flag5)
					{
						_button = (RectTransform)transform2;
						bool flag6 = (object)transform.GetType() != typeof(RectTransform);
						text = null;
						if (!flag6)
						{
							text = (string)(object)transform;
						}
						bool flag7 = text == null;
						num2 = (nint)array;
						color = (Color)0;
						nint num4 = (nint)typeof(RectTransform);
						if (!flag7)
						{
							goto IL_01d5;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
						num3 = num4;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
					throw new IndexOutOfRangeException();
				}
			}
			goto IL_0b8e;
			IL_01d5:
			bool flag8 = (object)_button == null;
			num2 = (nint)array;
			color = (Color)0;
			runtimeTypeHandle = (RuntimeTypeHandle)_button;
			float num5 = default;
			Vector2 vector = default;
			if (!flag8)
			{
				_button.SetParent(canvas, worldPositionStays: false);
				bool flag9 = (object)_button == null;
				num2 = unchecked((nint)null);
				color = (Color)0;
				text = (string)(object)canvas;
				runtimeTypeHandle = (RuntimeTypeHandle)_button;
				if (!flag9)
				{
					_button.anchorMax = (Vector2)num5;
					_button.anchorMin = (Vector2)num5;
					bool flag10 = (object)_button == null;
					num2 = unchecked((nint)null);
					color = (Color)0;
					text = (string)num5;
					runtimeTypeHandle = (RuntimeTypeHandle)_button;
					if (!flag10)
					{
						_button.pivot = (Vector2)num5;
						bool flag11 = (object)canvas == null;
						float num6 = num5;
						num2 = unchecked((nint)null);
						color = (Color)0;
						text = (string)num5;
						runtimeTypeHandle = (RuntimeTypeHandle)_button;
						if (!flag11)
						{
							Transform transform3 = canvas.Find("Link");
							bool flag12 = (object)transform3 == null;
							UnityEngine.Object obj2 = null;
							if (!flag12)
							{
								bool flag13 = (object)transform3.GetType() != typeof(RectTransform);
								obj2 = null;
								if (!flag13)
								{
									obj2 = transform3;
								}
							}
							UnityEngine.Object obj3;
							if (obj2 != null)
							{
								bool flag14 = (object)obj2 == null;
								num6 = num5;
								num2 = unchecked((nint)null);
								color = (Color)0;
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)obj2;
								if (flag14)
								{
									goto IL_0b8e;
								}
								Transform transform4 = ((Transform)obj2).Find("Icon_X");
								bool flag15 = (object)transform4 == null;
								obj3 = null;
								if (!flag15)
								{
									bool flag16 = (object)transform4.GetType() != typeof(RectTransform);
									Transform transform5 = null;
									if (!flag16)
									{
										transform5 = transform4;
									}
									obj3 = transform5;
								}
							}
							else
							{
								obj3 = null;
							}
							bool flag17 = obj2 != null;
							bool flag18 = !flag17;
							num2 = unchecked((nint)null);
							if (!flag18)
							{
								bool flag19 = obj3 != null;
								bool flag20 = !flag19;
								num2 = unchecked((nint)null);
								if (!flag20)
								{
									bool flag21 = (object)obj2 == null;
									num6 = num5;
									num2 = unchecked((nint)null);
									color = (Color)0;
									text = null;
									runtimeTypeHandle = (RuntimeTypeHandle)obj3;
									if (!flag21)
									{
										int siblingIndex = ((Transform)obj2).GetSiblingIndex();
										bool flag22 = (object)_button == null;
										num6 = num5;
										num2 = unchecked((nint)null);
										color = (Color)0;
										text = null;
										runtimeTypeHandle = (RuntimeTypeHandle)obj2;
										if (!flag22)
										{
											int siblingIndex2 = siblingIndex + 1;
											_button.SetSiblingIndex(siblingIndex2);
											Vector2 anchoredPosition = ((RectTransform)obj2).anchoredPosition;
											bool flag23 = (object)obj3 == null;
											num6 = num5;
											num2 = unchecked((nint)null);
											color = (Color)0;
											text = null;
											runtimeTypeHandle = (RuntimeTypeHandle)obj2;
											if (!flag23)
											{
												Vector2 anchoredPosition2 = ((RectTransform)obj3).anchoredPosition;
												object obj4 = anchoredPosition2 + anchoredPosition;
												Vector2 sizeDelta = ((RectTransform)obj3).sizeDelta;
												float num7 = (float)sizeDelta * 0.5f;
												float num8 = num7 + 16f;
												num6 = num8 + (float)obj4;
												bool flag24 = (object)_button == null;
												num2 = unchecked((nint)null);
												color = (Color)0;
												text = null;
												runtimeTypeHandle = (RuntimeTypeHandle)obj3;
												if (!flag24)
												{
													_button.anchoredPosition = (Vector2)num5;
													vector = anchoredPosition;
													num6 = num5;
													num2 = unchecked((nint)null);
													goto IL_069e;
												}
											}
										}
									}
									goto IL_0b8e;
								}
							}
							Debug.LogWarning("[Buy] Link/Icon_X not found in StartMenu; the button stays at the centre.");
							num6 = num5;
							goto IL_069e;
						}
					}
				}
			}
			goto IL_0b8e;
			IL_0b8e:
			throw new NullReferenceException();
			IL_069e:
			Image image = gameObject.AddComponent<Image>();
			bool flag25 = (object)image == null;
			color = (Color)0;
			text = (string)0;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag25)
			{
				nint num9 = (nint)image;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44DC0]");
				float num6 = 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1130 @ r8_v17 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
				color = (Color)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1130 @ r8_v17 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
				num2 = 0;
				image.color = (Color)(&vector);
				Button button = gameObject.AddComponent<Button>();
				bool flag26 = (object)button == null;
				text = (string)0;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag26)
				{
					button.transition = Selectable.Transition.None;
					button.targetGraphic = image;
					UnityAction unityAction = Open;
					bool flag27 = button.onClick == null;
					num2 = 0;
					color = (Color)0;
					text = (string)(object)this;
					runtimeTypeHandle = (RuntimeTypeHandle)unityAction;
					if (!flag27)
					{
						button.onClick.AddListener(unityAction);
						Type[] array2 = new Type[1];
						Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
						bool flag28 = array2 == null;
						num2 = unchecked((nint)null);
						color = (Color)0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
						if (!flag28)
						{
							if ((object)typeFromHandle2 != null)
							{
								nint num10 = (nint)array2;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1187 @ rdx_v52 (Il2CppClass<System.Type[]>)+40]");
								object obj5 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj6 = default;
								bool flag29 = obj6 == null;
								num2 = unchecked((nint)null);
								color = (Color)0;
								Type type2 = typeFromHandle2;
								if (flag29)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									IntPtr intPtr = default;
									throw intPtr;
								}
							}
							array2[0] = typeFromHandle2;
							GameObject gameObject2 = new GameObject("Highlight", array2);
							bool flag30 = (object)gameObject2 == null;
							num2 = (nint)array2;
							color = (Color)0;
							text = "Highlight";
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
							if (!flag30)
							{
								Transform transform6 = gameObject2.transform;
								bool flag31 = (object)transform6 == null;
								num2 = (nint)array2;
								color = (Color)0;
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
								if (!flag31)
								{
									transform6.SetParent(_button, worldPositionStays: false);
									Image image2 = (_band = gameObject2.AddComponent<Image>());
									color = (Color)_band;
									float num11 = 65296f / 255f;
									float num12 = 255f / 255f;
									float num13 = 16715800f / 255f;
									bool flag32 = (object)_band == null;
									num6 = 56f / 255f;
									num2 = unchecked((nint)null);
									text = (string)(object)image2;
									runtimeTypeHandle = (RuntimeTypeHandle)65296;
									if (!flag32)
									{
										float r = color.r;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1223 @ r8_v25 (System.Single)+2B0]");
										num2 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1223 @ r8_v25 (System.Single)+2A8] (should have been resolved before IL gen)");
										runtimeTypeHandle = (RuntimeTypeHandle)_band;
										bool flag33 = (object)_band == null;
										num6 = num5;
										float num14 = default;
										text = (string)(&num14);
										if (!flag33)
										{
											IntPtr value = runtimeTypeHandle.value;
											Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1247 @ r8_v27 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
											gameObject2.SetActive(value: false);
											float num15 = default;
											Text label = NewText("Label", _button, 32, (Color)(&num15));
											_label = label;
											num6 = 65514f / 255f;
											num13 = 255f / 255f;
											num11 = 16771810f / 255f;
											Text dday = NewText("DDay", _button, 19, (Color)(&vector));
											_dday = dday;
											LicenseButtonHover licenseButtonHover = gameObject.AddComponent<LicenseButtonHover>();
											bool flag34 = (object)licenseButtonHover == null;
											num12 = num5;
											num2 = 19;
											color = (Color)(&vector);
											text = (string)0;
											runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
											if (!flag34)
											{
												licenseButtonHover.highlight = gameObject2;
												return;
											}
										}
									}
								}
							}
						}
					}
				}
			}
			goto IL_0b8e;
		}

		private unsafe static Text NewText(string name, Transform parent, int size, Color color)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_0042: Expected VT, but got Obj
			//IL_0075: Expected I, but got Obj
			//IL_0085: Expected Obj, but got I
			//IL_00ae: Expected VT, but got Obj
			//IL_011e: Expected I4, but got Obj
			//IL_0127: Expected VT, but got I4
			//IL_0137: Expected VT, but got Obj
			//IL_0169: Expected I4, but got Obj
			//IL_0172: Expected VT, but got I4
			//IL_017f: Expected VT, but got Obj
			//IL_01d2: Expected VT, but got I4
			//IL_01d8: Expected Obj, but got I
			//IL_01e0: Expected VT, but got Obj
			//IL_0203: Expected I, but got Obj
			//IL_0213: Expected VT, but got I
			//IL_0220: Expected VT, but got Ref
			//IL_025c: Expected I, but got Obj
			//IL_029c: Expected Obj, but got I
			//IL_02a4: Expected VT, but got Obj
			//IL_02bf: Expected VT, but got Ref
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			int num = size;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v177 @ rdx_v22 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag2 = obj == null;
					num = size;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj2 = default;
						throw obj2;
					}
				}
				if (array.Length <= 0)
				{
					return (Text)(object)new IndexOutOfRangeException();
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag3 = (object)gameObject == null;
				num = (int)array;
				Color color2 = (Color)0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag3)
				{
					Transform transform = gameObject.transform;
					bool flag4 = (object)transform == null;
					num = (int)array;
					color2 = (Color)0;
					text = null;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						transform.SetParent(parent, worldPositionStays: false);
						Text text2 = gameObject.AddComponent<Text>();
						bool flag5 = (object)text2 == null;
						num = 0;
						color2 = (Color)0;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							text2.fontSize = size;
							nint num3 = (nint)text2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v320 @ r8_v7 (Il2CppClass<UnityEngine.UI.Text>)+2A8]");
							color2 = (Color)0;
							object obj3 = default;
							text2.color = (Color)(&obj3);
							text2.alignment = TextAnchor.MiddleCenter;
							text2.horizontalOverflow = HorizontalWrapMode.Overflow;
							text2.verticalOverflow = VerticalWrapMode.Overflow;
							nint num4 = (nint)text2;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v335 @ r8_v12 (Il2CppClass<UnityEngine.UI.Text>)+2D0]");
							num = 0;
							text2.raycastTarget = false;
							Outline outline = gameObject.AddComponent<Outline>();
							bool flag6 = (object)outline == null;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag6)
							{
								outline.effectColor = (Color)(&obj3);
								Vector2 effectDistance = default;
								outline.effectDistance = effectDistance;
								return text2;
							}
						}
					}
				}
			}
			throw new NullReferenceException();
		}

		private void BuildContent(Transform body)
		{
			//IL_0082: Expected I, but got Obj
			//IL_008b: Expected Obj, but got I4
			//IL_011c: Expected VT, but got Obj
			//IL_0134: Expected I, but got Obj
			//IL_01ed: Expected I, but got Obj
			//IL_01f5: Expected I, but got Obj
			//IL_0188: Expected I, but got Obj
			//IL_0198: Expected Obj, but got I
			//IL_01be: Expected I, but got Obj
			//IL_0245: Expected Obj, but got I4
			//IL_024d: Expected I, but got Obj
			//IL_0666: Expected Obj, but got I4
			//IL_0674: Expected I, but got Obj
			//IL_0353: Expected Obj, but got I4
			//IL_0361: Expected I, but got Obj
			//IL_069a: Expected Obj, but got I4
			//IL_06a8: Expected I, but got Obj
			//IL_06be: Expected I, but got Obj
			//IL_03aa: Expected Obj, but got I4
			//IL_03af: Expected I, but got Obj
			//IL_0400: Expected Obj, but got I4
			//IL_0405: Expected I, but got Obj
			//IL_040d: Expected Obj, but got VT
			//IL_0456: Expected Obj, but got I4
			//IL_045b: Expected I, but got Obj
			//IL_0463: Expected Obj, but got VT
			//IL_06da: Expected I, but got Obj
			//IL_06fa: Expected F4, but got I
			//IL_071c: Expected Obj, but got I4
			//IL_0721: Expected I, but got Obj
			//IL_0729: Expected Obj, but got I
			//IL_04e9: Expected Obj, but got I4
			//IL_04ee: Expected I, but got Obj
			//IL_04f4: Expected Obj, but got I
			//IL_05a3: Expected Obj, but got I4
			//IL_05a8: Expected I, but got Obj
			//IL_05ae: Expected Obj, but got I
			bool flag = (object)body == null;
			Text text = (Text)(object)body;
			Text text2 = (Text)(object)this;
			if (!flag)
			{
				Text text3 = (_body = body.GetComponent<Text>());
				text2 = _body;
				bool flag2 = (object)_body == null;
				text = text3;
				if (!flag2)
				{
					_body.alignment = TextAnchor.UpperCenter;
					text2 = _body;
					bool flag3 = (object)_body == null;
					nint num = unchecked((nint)null);
					text = (Text)1;
					if (!flag3)
					{
						_body.supportRichText = true;
						ContentSizeFitter component = body.GetComponent<ContentSizeFitter>();
						if (component != null)
						{
							UnityEngine.Object.Destroy(component);
						}
						Type[] array = new Type[1];
						Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
						bool flag4 = array == null;
						num = unchecked((nint)null);
						text = null;
						text2 = (Text)(object)typeof(RectTransform);
						if (!flag4)
						{
							bool flag5 = (object)typeFromHandle == null;
							Text text4 = (Text)(object)typeof(RectTransform);
							if (!flag5)
							{
								nint num2 = (nint)array;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v587 @ rdx_v43 (Il2CppClass<System.Type[]>)+40]");
								text = (Text)0;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
								object obj = default;
								bool flag6 = obj == null;
								text4 = (Text)(object)typeFromHandle;
								num = unchecked((nint)null);
								text2 = (Text)(object)typeFromHandle;
								if (flag6)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
									IntPtr intPtr = default;
									throw intPtr;
								}
							}
							bool flag7 = array.Length <= 0;
							num = unchecked((nint)null);
							nint num3 = (nint)text4;
							if (flag7)
							{
								IndexOutOfRangeException ex = new IndexOutOfRangeException();
								goto IL_0742;
							}
							array[0] = typeFromHandle;
							GameObject gameObject = new GameObject("Content", array);
							bool flag8 = (object)gameObject == null;
							object obj2 = 0;
							num = (nint)array;
							text = (Text)(object)"Content";
							text2 = (Text)(object)gameObject;
							if (!flag8)
							{
								Transform transform = gameObject.transform;
								if ((object)transform == null)
								{
									_content = null;
								}
								else
								{
									bool flag9 = (object)transform.GetType() != typeof(RectTransform);
									Transform transform2 = null;
									if (!flag9)
									{
										transform2 = transform;
									}
									bool flag10 = (object)transform2 == null;
									obj2 = 0;
									num = (nint)typeof(RectTransform);
									if (flag10)
									{
										goto IL_0737;
									}
									_content = (RectTransform)transform2;
									bool flag11 = (object)transform.GetType() != typeof(RectTransform);
									Transform transform3 = null;
									if (!flag11)
									{
										transform3 = transform;
									}
									bool flag12 = (object)transform3 == null;
									obj2 = 0;
									num = (nint)typeof(RectTransform);
									IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
									num3 = (nint)typeof(RectTransform);
									if (flag12)
									{
										goto IL_0742;
									}
								}
								Transform parent = body.parent;
								bool flag13 = (object)_content == null;
								obj2 = 0;
								num = (nint)typeof(RectTransform);
								text = null;
								text2 = (Text)(object)body;
								if (!flag13)
								{
									_content.SetParent(parent, worldPositionStays: false);
									bool flag14 = (object)_content == null;
									obj2 = 0;
									num = unchecked((nint)null);
									text = (Text)(object)parent;
									text2 = (Text)(object)_content;
									if (!flag14)
									{
										Vector2 vector = default;
										_content.anchorMin = vector;
										bool flag15 = (object)_content == null;
										Vector2 vector2 = vector;
										obj2 = 0;
										num = unchecked((nint)null);
										text = (Text)vector;
										text2 = (Text)(object)_content;
										if (!flag15)
										{
											_content.anchorMax = vector;
											bool flag16 = (object)_content == null;
											vector2 = vector;
											obj2 = 0;
											num = unchecked((nint)null);
											text = (Text)vector;
											text2 = (Text)(object)_content;
											if (!flag16)
											{
												_content.pivot = vector;
												text2 = (Text)(object)_content;
												nint num4 = (nint)typeof(Vector2);
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v135 @ rax_v36 (Il2CppClass<UnityEngine.Vector2>)+B8]");
												nint num5 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v123 @ rdx_v29 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
												float num6 = 0f;
												bool flag17 = (object)_content == null;
												vector2 = vector;
												obj2 = 0;
												num = unchecked((nint)null);
												text = (Text)num5;
												if (!flag17)
												{
													_content.offsetMax = vector;
													_content.offsetMin = vector;
													VerticalLayoutGroup verticalLayoutGroup = gameObject.AddComponent<VerticalLayoutGroup>();
													bool flag18 = (object)verticalLayoutGroup == null;
													vector2 = vector;
													obj2 = 0;
													num = unchecked((nint)null);
													text = (Text)0;
													text2 = (Text)(object)gameObject;
													if (!flag18)
													{
														verticalLayoutGroup.spacing = 18f;
														verticalLayoutGroup.childAlignment = TextAnchor.UpperCenter;
														verticalLayoutGroup.childControlWidth = true;
														verticalLayoutGroup.childControlHeight = true;
														verticalLayoutGroup.childForceExpandWidth = true;
														verticalLayoutGroup.childForceExpandHeight = false;
														ContentSizeFitter contentSizeFitter = gameObject.AddComponent<ContentSizeFitter>();
														bool flag19 = (object)contentSizeFitter == null;
														num6 = 18f;
														vector2 = vector;
														obj2 = 0;
														num = unchecked((nint)null);
														text = (Text)0;
														text2 = (Text)(object)gameObject;
														if (!flag19)
														{
															contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
															body.SetParent(_content, worldPositionStays: false);
															return;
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
			IL_0742:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_0737;
			IL_0737:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}

		private static void Listen(Transform t, UnityAction action)
		{
			Button button;
			if (t != null)
			{
				Button component = t.GetComponent<Button>();
				button = component;
			}
			else
			{
				button = null;
			}
			if (button != null)
			{
				button.onClick.RemoveAllListeners();
				button.onClick.AddListener(action);
			}
		}

		private void Update()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70C1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			if (num != _lang)
			{
				Refresh();
			}
			if (_panel != null && _panel.activeSelf && PointerInput.RightPressedThisFrame && _panel != null)
			{
				_panel.SetActive(value: false);
			}
		}

		private void Refresh()
		{
			//IL_0050: Expected Obj, but got I4
			//IL_0059: Expected Obj, but got I4
			//IL_0067: Expected I, but got Obj
			//IL_00ac: Expected Obj, but got I
			//IL_00ce: Expected Obj, but got I4
			//IL_00d8: Expected I, but got Obj
			//IL_0131: Expected Obj, but got I
			//IL_0153: Expected Obj, but got I4
			//IL_0292: Expected Obj, but got I4
			//IL_029b: Expected Obj, but got I4
			//IL_01b6: Expected Obj, but got I
			//IL_01d8: Expected Obj, but got I4
			//IL_023b: Expected Obj, but got I
			//IL_025d: Expected Obj, but got I4
			//IL_03d0: Expected I, but got Obj
			//IL_02d0: Expected Obj, but got I4
			//IL_037c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0381: Expected Obj, but got Unknown
			//IL_03e6: Expected I, but got Obj
			//IL_03f6: Expected Obj, but got I
			//IL_0406: Expected Obj, but got I
			//IL_041f: Expected I, but got Obj
			//IL_0305: Expected Obj, but got I4
			//IL_044e: Expected Obj, but got I
			//IL_045e: Expected Obj, but got I
			//IL_048b: Expected I, but got Obj
			//IL_0334: Expected Obj, but got I4
			//IL_0341: Expected I, but got Obj
			//IL_04c6: Expected I, but got Obj
			//IL_036e: Expected Obj, but got I4
			//IL_04f2: Expected I, but got Obj
			//IL_05ad: Expected Obj, but got I4
			//IL_05b5: Expected Obj, but got I4
			//IL_05bf: Expected I, but got Obj
			//IL_0618: Expected F4, but got I4
			//IL_0ae5: Expected Obj, but got I4
			//IL_0af4: Expected I, but got Obj
			//IL_064c: Expected Obj, but got I4
			//IL_0654: Expected Obj, but got VT
			//IL_065e: Expected I, but got Obj
			//IL_06a4: Expected Obj, but got I4
			//IL_06b3: Expected I, but got Obj
			//IL_06d8: Expected I, but got Obj
			//IL_0703: Expected Obj, but got I4
			//IL_070b: Expected Obj, but got VT
			//IL_0721: Expected Obj, but got I
			//IL_0731: Expected Obj, but got I
			//IL_075b: Expected VT, but got I4
			//IL_0b86: Expected Obj, but got I4
			//IL_0b90: Expected I, but got Obj
			//IL_0b39: Expected Obj, but got I4
			//IL_0b48: Expected I, but got Obj
			//IL_0773: Expected I, but got Obj
			//IL_079e: Expected Obj, but got I4
			//IL_085a: Expected Obj, but got I4
			//IL_0862: Expected Obj, but got VT
			//IL_086a: Expected I, but got Obj
			//IL_07b4: Expected Obj, but got I
			//IL_07c4: Expected Obj, but got I
			//IL_08ef: Expected Obj, but got I4
			//IL_08fd: Expected I, but got Obj
			//IL_0982: Expected Obj, but got I4
			//IL_0991: Expected I, but got Obj
			//IL_0913: Expected I, but got Obj
			//IL_0923: Expected Obj, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70C1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int lang = PlayerPrefs.GetInt("Language", 0);
			_lang = lang;
			Font font = CurrentFont();
			Text[] array = new Text[4];
			bool flag = array == null;
			object obj = 0;
			UnityEngine.Object obj2 = (UnityEngine.Object)4;
			nint num = (nint)typeof(Text[]);
			if (!flag)
			{
				if ((object)_label != null)
				{
					object obj3 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v406 @ rdx_v59+40]");
					obj2 = (UnityEngine.Object)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj4 = default;
					bool flag2 = obj4 == null;
					obj = 0;
					num = (nint)_label;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Text text = default;
						throw text;
					}
				}
				array[0] = _label;
				if ((object)_dday != null)
				{
					object obj5 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v603 @ rdx_v57+40]");
					object obj6 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj7 = default;
					bool flag3 = obj7 == null;
					obj = 0;
					Text dday = _dday;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Text text2 = default;
						throw text2;
					}
				}
				array[1] = _dday;
				if ((object)_title != null)
				{
					object obj8 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v722 @ rdx_v55+40]");
					object obj9 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj10 = default;
					bool flag4 = obj10 == null;
					obj = 0;
					Text title = _title;
					if (flag4)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Text text3 = default;
						throw text3;
					}
				}
				array[2] = _title;
				if ((object)_body != null)
				{
					object obj11 = array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v792 @ rdx_v53+40]");
					object obj12 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj13 = default;
					bool flag5 = obj13 == null;
					obj = 0;
					Text body = _body;
					if (flag5)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						object obj14 = default;
						throw obj14;
					}
				}
				array[3] = _body;
				obj = 0;
				object obj15 = 0;
				Vector2 vector = default;
				RectTransform rectTransform3 = default;
				while (true)
				{
					if ((nint)obj15 < array.Length)
					{
						bool flag6 = array[obj15] != null;
						bool flag7 = !flag6;
						obj = 0;
						if (!flag7)
						{
							bool flag8 = font != null;
							bool flag9 = !flag8;
							obj = 0;
							if (!flag9)
							{
								bool flag10 = (object)array[obj15] == null;
								obj = 0;
								obj2 = null;
								num = (nint)font;
								if (flag10)
								{
									break;
								}
								array[obj15].font = font;
								obj = 0;
							}
						}
						obj15++;
						continue;
					}
					string text4 = DDay();
					Text label = _label;
					string text5 = LockerTexts.Get("buy.button");
					bool flag11 = (object)_label == null;
					obj2 = null;
					num = unchecked((nint)"buy.button");
					if (flag11)
					{
						break;
					}
					nint num2 = (nint)label;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v935 @ r8_v9 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
					object obj16 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v935 @ r8_v9 (Il2CppClass<UnityEngine.UI.Text>)+5F0]");
					obj = 0;
					_label.text = text5;
					num = (nint)_dday;
					bool flag12 = (object)_dday == null;
					obj2 = (UnityEngine.Object)(object)text5;
					if (flag12)
					{
						break;
					}
					object obj17 = num;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v939 @ r8_v11+5F0]");
					obj = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v939 @ r8_v11+5E8] (should have been resolved before IL gen)");
					bool flag13 = (object)_dday == null;
					obj2 = (UnityEngine.Object)(object)text4;
					num = (nint)_dday;
					if (flag13)
					{
						break;
					}
					GameObject gameObject = _dday.gameObject;
					bool flag14 = text4 == null;
					obj2 = null;
					num = (nint)_dday;
					if (flag14)
					{
						break;
					}
					bool flag15 = (object)gameObject == null;
					obj2 = null;
					num = (nint)_dday;
					if (flag15)
					{
						break;
					}
					int num3 = text4.Length ^ text4.Length;
					int num4 = text4.Length & num3;
					bool flag16 = num4 < 0;
					bool flag17 = text4.Length < 0;
					bool flag18 = text4.Length == 0;
					bool flag19 = flag17 == flag16;
					bool flag20 = !flag18;
					bool flag21 = flag20 & flag19;
					gameObject.SetActive(flag21);
					bool flag22 = (object)_label == null;
					obj = 0;
					obj2 = (UnityEngine.Object)flag21;
					num = (nint)_label;
					if (flag22)
					{
						break;
					}
					RectTransform rectTransform = _label.rectTransform;
					float num5;
					if (text4.Length > 0)
					{
						num5 = 9f;
					}
					else
					{
						num5 = 0f;
					}
					bool flag23 = (object)rectTransform == null;
					obj = 0;
					obj2 = null;
					num = (nint)_label;
					if (flag23)
					{
						break;
					}
					rectTransform.anchoredPosition = vector;
					bool flag24 = (object)_dday == null;
					Vector2 vector2 = vector;
					obj = 0;
					obj2 = (UnityEngine.Object)vector;
					num = (nint)_dday;
					if (flag24)
					{
						break;
					}
					RectTransform rectTransform2 = _dday.rectTransform;
					bool flag25 = (object)rectTransform2 == null;
					vector2 = vector;
					num5 = -20f;
					obj = 0;
					obj2 = null;
					num = (nint)_dday;
					if (flag25)
					{
						break;
					}
					rectTransform2.anchoredPosition = vector;
					num = (nint)_label;
					bool flag26 = (object)_label == null;
					vector2 = vector;
					num5 = -20f;
					obj = 0;
					obj2 = (UnityEngine.Object)vector;
					if (flag26)
					{
						break;
					}
					object obj18 = num;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v976 @ rdx_v33+630]");
					obj2 = (UnityEngine.Object)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v976 @ rdx_v33+628] (should have been resolved before IL gen)");
					bool flag27 = text4.Length <= 0;
					Vector2 vector3 = (Vector2)0;
					if (!flag27)
					{
						num = (nint)_dday;
						bool flag28 = (object)_dday == null;
						vector2 = vector;
						num5 = -20f;
						obj = 0;
						if (flag28)
						{
							break;
						}
						object obj19 = num;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1016 @ rdx_v47+630]");
						obj2 = (UnityEngine.Object)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1016 @ rdx_v47+628] (should have been resolved before IL gen)");
						vector3 = vector;
					}
					if (vector > vector3)
					{
						bool flag29 = (object)_band == null;
						vector2 = vector;
						num5 = -20f;
						obj = 0;
						num = (nint)_band;
						if (flag29)
						{
							break;
						}
						rectTransform3 = _band.rectTransform;
						if (text4.Length > 0)
						{
							num5 = 66f;
						}
						else
						{
							num5 = 54f;
						}
					}
					bool flag30 = (object)rectTransform3 == null;
					vector2 = vector;
					obj = 0;
					obj2 = null;
					num = (nint)_band;
					if (flag30)
					{
						break;
					}
					rectTransform3.sizeDelta = vector;
					bool flag31 = (object)_button == null;
					vector2 = vector;
					obj = 0;
					obj2 = (UnityEngine.Object)vector;
					num = (nint)rectTransform3;
					if (flag31)
					{
						break;
					}
					_button.sizeDelta = vector;
					if (_title != null)
					{
						Text title2 = _title;
						string text6 = LockerTexts.Get("buy.button");
						bool flag32 = (object)_title == null;
						vector2 = vector;
						obj = 0;
						obj2 = null;
						num = unchecked((nint)"buy.button");
						if (flag32)
						{
							break;
						}
						nint num6 = (nint)title2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1101 @ r8_v21 (Il2CppClass<UnityEngine.UI.Text>)+5E8]");
						obj16 = 0;
						_title.text = text6;
					}
					if (_panel != null)
					{
						bool flag33 = (object)_panel == null;
						vector2 = vector;
						obj = 0;
						obj2 = null;
						num = (nint)_panel;
						if (flag33)
						{
							break;
						}
						if (_panel.activeSelf)
						{
							FillBody();
						}
					}
					return;
				}
			}
			throw new NullReferenceException();
		}

		private static string DDay()
		{
			//IL_00c3: Expected I, but got Obj
			DateTime now = DateTime.Now;
			DateTime dateTime = default;
			DateTime date = dateTime.Date;
			TimeSpan timeSpan = ReleaseDate - date;
			TimeSpan timeSpan2 = default;
			int days = timeSpan2.Days;
			if (days > 0)
			{
				object[] array = new object[1];
				Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
				if (array != null)
				{
					object obj = default;
					if (obj != null)
					{
						nint num = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj2 = default;
						if (obj2 == null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							object obj3 = default;
							throw obj3;
						}
					}
					array[0] = obj;
					return LockerTexts.Format("buy.dday", array);
				}
				return (string)(object)new NullReferenceException();
			}
			return "";
		}

		private Font CurrentFont()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70C1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			if (num == 4 && _license != null)
			{
				LicenseMenu license = _license;
				if ((object)_license != null)
				{
					if (!(license.simplifiedChineseFont != null))
					{
						goto IL_00f8;
					}
					LicenseMenu license2 = _license;
					if ((object)_license != null)
					{
						return license2.simplifiedChineseFont;
					}
				}
				goto IL_0140;
			}
			goto IL_00f8;
			IL_00f8:
			if (!(DataManager.instance != null))
			{
				return LanguageManager.GetCurrentFont();
			}
			if ((object)DataManager.instance != null)
			{
				return DataManager.instance.GetCurrentFont();
			}
			goto IL_0140;
			IL_0140:
			return (Font)(object)new NullReferenceException();
		}

		public void Open()
		{
			if (_panel != null)
			{
				Refresh();
				FillBody();
				_panel.SetActive(value: true);
			}
		}

		public void Close()
		{
			if (_panel != null)
			{
				_panel.SetActive(value: false);
			}
		}

		private unsafe void FillBody()
		{
			//IL_00c4: Expected Obj, but got I4
			//IL_01d3: Expected Obj, but got I4
			bool flag = _links == null;
			string text = (string)(object)this;
			if (!flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				UnityEngine.Object obj = default;
				while (enumerator.MoveNext())
				{
					if (obj != null)
					{
						UnityEngine.Object.Destroy(obj);
					}
				}
				((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
				text = (string)(object)_links;
				if (_links != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ rcx_v2 (System.String)+1C]");
					_ = (nint)0 + (nint)1;
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ rcx_v2 (System.String)+18]");
					if ((nint)0 > (nint)0)
					{
						int stringLength = text.Length;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v88 @ rcx_v2 (System.String)+18]");
						Array.Clear((Array)stringLength, 0, 0);
					}
					if (!(_body != null))
					{
						goto IL_0192;
					}
					string text2 = DDay();
					bool flag2 = text2 == null;
					text = null;
					if (!flag2)
					{
						string text4;
						if (text2.Length > 0)
						{
							string text3 = "<b>" + text2 + "</b>\n\n";
							text4 = text3;
						}
						else
						{
							text4 = "";
						}
						string text5 = LockerTexts.Get("buy.notice");
						string text6 = text4 + text5;
						if ((object)_body != null)
						{
							_body.text = text6;
							goto IL_0192;
						}
					}
				}
			}
			throw new NullReferenceException();
			IL_0192:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70C1]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			bool flag3 = num == 0;
			string key;
			string url;
			if (!flag3)
			{
				object obj2 = num - 1;
				if (!flag3)
				{
					if ((nint)obj2 != 1)
					{
						AddLink("buy.link.payment", "https://tongren.jp/maniax/index.html");
						key = "buy.link.dlsite";
						url = "https://www.dlsite.com/maniax/circle/profile/=/maker_id/RG75353.html";
					}
					else
					{
						AddLink("buy.link.dlsite", "https://www.dlsite.com/maniax/circle/profile/=/maker_id/RG75353.html");
						key = "buy.link.patreon";
						url = "https://www.patreon.com/c/wmgames/shop";
					}
				}
				else
				{
					key = "buy.link.patreon";
					url = "https://www.patreon.com/c/wmgames/shop";
				}
			}
			else
			{
				AddLink("buy.link.dlsite", "https://www.dlsite.com/maniax/circle/profile/=/maker_id/RG75353.html");
				key = "buy.link.fanza";
				url = "https://www.dmm.co.jp/dc/doujin/-/list/=/article=maker/id=214629/";
			}
			AddLink(key, url);
		}

		private unsafe void AddLink(string key, string url)
		{
			//IL_0057: Expected VT, but got Obj
			//IL_00ba: Expected I, but got Obj
			//IL_00ca: Expected Obj, but got I
			//IL_0108: Expected Obj, but got I
			//IL_018b: Expected I, but got Obj
			//IL_01cb: Expected I, but got Obj
			//IL_0220: Expected I, but got Obj
			//IL_022b: Expected Obj, but got I
			//IL_029f: Expected I, but got Obj
			//IL_02e8: Expected VT, but got Obj
			//IL_0300: Expected I, but got Obj
			//IL_0306: Expected Obj, but got I
			//IL_03df: Expected I, but got Obj
			//IL_03ed: Expected Obj, but got I
			//IL_0351: Expected I, but got Obj
			//IL_0361: Expected Obj, but got I
			//IL_0376: Expected Obj, but got I
			//IL_0395: Expected Obj, but got I
			//IL_03a2: Expected I, but got Obj
			//IL_03b0: Expected Obj, but got I
			//IL_0439: Expected I, but got Obj
			//IL_048b: Expected I, but got Obj
			//IL_04de: Expected I, but got Obj
			//IL_04e9: Expected Obj, but got I
			//IL_050d: Expected I, but got Obj
			//IL_051d: Expected Obj, but got I
			//IL_0588: Expected I, but got Obj
			//IL_0591: Expected Obj, but got I4
			//IL_05a7: Expected I, but got Obj
			//IL_05b7: Expected Obj, but got I
			//IL_05c4: Expected VT, but got Ref
			//IL_05ed: Expected I, but got Obj
			//IL_05f3: Expected Obj, but got I
			//IL_0624: Expected F4, but got I
			//IL_0634: Expected F4, but got I
			//IL_0644: Expected F4, but got I
			//IL_0651: Expected VT, but got Ref
			//IL_0683: Expected I, but got Obj
			//IL_0689: Expected Obj, but got I
			//IL_06d3: Expected VT, but got Obj
			//IL_06eb: Expected I, but got Obj
			//IL_07bd: Expected I, but got Obj
			//IL_073b: Expected I, but got Obj
			//IL_074b: Expected Obj, but got I
			//IL_0771: Expected I, but got Obj
			//IL_078e: Expected Obj, but got I
			//IL_0816: Expected I, but got Obj
			//IL_0856: Expected I, but got Obj
			//IL_0a68: Expected I, but got Obj
			//IL_0aa1: Expected VT, but got F4
			//IL_0ab3: Expected VT, but got F4
			//IL_0ac6: Expected I, but got Obj
			//IL_0ae6: Expected F4, but got I
			//IL_0af3: Expected VT, but got F4
			//IL_0b00: Expected VT, but got F4
			//IL_08ff: Expected I, but got Obj
			//IL_0944: Expected VT, but got Ref
			_003C_003Ec__DisplayClass31_0 CS_0024_003C_003E8__locals4 = new _003C_003Ec__DisplayClass31_0();
			bool flag = CS_0024_003C_003E8__locals4 == null;
			string text = null;
			NullReferenceException ex;
			if (!flag)
			{
				string url2 = default;
				CS_0024_003C_003E8__locals4.url = url2;
				if (!(_content != null))
				{
					return;
				}
				Type[] array = new Type[1];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag2 = array == null;
				url2 = null;
				text = null;
				if (!flag2)
				{
					bool flag3 = (object)typeFromHandle == null;
					string text2 = null;
					Type typeFromHandle2 = typeof(RectTransform);
					Type[] array2;
					if (!flag3)
					{
						nint num = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v667 @ rdx_v78 (Il2CppClass<System.Type[]>)+40]");
						text2 = (string)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj = default;
						bool flag4 = obj == null;
						typeFromHandle2 = typeFromHandle;
						array2 = array;
						url2 = null;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v667 @ rdx_v78 (Il2CppClass<System.Type[]>)+40]");
						string text3 = (string)0;
						Type type = typeFromHandle;
						if (flag4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							List<GameObject> list = default;
							throw list;
						}
					}
					bool flag5 = array.Length <= 0;
					array2 = array;
					url2 = null;
					if (flag5)
					{
						goto IL_0984;
					}
					array[0] = typeFromHandle;
					GameObject gameObject = new GameObject("LinkRow", array);
					bool flag6 = (object)gameObject == null;
					nint num2 = unchecked((nint)null);
					url2 = (string)(object)array;
					text = "LinkRow";
					if (!flag6)
					{
						Transform transform = gameObject.transform;
						bool flag7 = (object)transform == null;
						num2 = unchecked((nint)null);
						url2 = (string)(object)array;
						text = null;
						if (!flag7)
						{
							transform.SetParent(_content, worldPositionStays: false);
							HorizontalLayoutGroup horizontalLayoutGroup = gameObject.AddComponent<HorizontalLayoutGroup>();
							bool flag8 = (object)horizontalLayoutGroup == null;
							num2 = unchecked((nint)null);
							url2 = null;
							text = (string)0;
							if (!flag8)
							{
								horizontalLayoutGroup.childAlignment = TextAnchor.MiddleCenter;
								horizontalLayoutGroup.childControlWidth = true;
								horizontalLayoutGroup.childControlHeight = true;
								horizontalLayoutGroup.childForceExpandWidth = false;
								horizontalLayoutGroup.childForceExpandHeight = false;
								bool flag9 = _links == null;
								num2 = unchecked((nint)null);
								url2 = null;
								text = null;
								if (!flag9)
								{
									_links.Add(gameObject);
									Type[] array3 = new Type[1];
									Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
									bool flag10 = array3 == null;
									num2 = unchecked((nint)null);
									url2 = (string)0;
									text = null;
									if (!flag10)
									{
										bool flag11 = (object)typeFromHandle3 == null;
										text2 = null;
										typeFromHandle2 = typeof(RectTransform);
										if (!flag11)
										{
											nint num3 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v982 @ rdx_v76 (Il2CppClass<System.Type[]>)+40]");
											GameObject gameObject2 = (GameObject)0;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v982 @ rdx_v76 (Il2CppClass<System.Type[]>)+40]");
											((List<GameObject>)(object)typeFromHandle3).Add((GameObject)0);
											object obj2 = default;
											bool flag12 = obj2 == null;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v982 @ rdx_v76 (Il2CppClass<System.Type[]>)+40]");
											text2 = (string)0;
											typeFromHandle2 = typeFromHandle3;
											num2 = unchecked((nint)null);
											array2 = (Type[])(object)typeFromHandle3;
											url2 = (string)0;
											List<GameObject> list2 = (List<GameObject>)(object)typeFromHandle3;
											if (flag12)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												Type type2 = default;
												throw type2;
											}
										}
										bool flag13 = array3.Length <= 0;
										num2 = unchecked((nint)null);
										array2 = (Type[])(object)typeFromHandle3;
										url2 = (string)0;
										if (flag13)
										{
											goto IL_0984;
										}
										array3[0] = typeFromHandle3;
										GameObject gameObject3 = new GameObject("Link", array3);
										bool flag14 = (object)gameObject3 == null;
										num2 = unchecked((nint)null);
										url2 = (string)(object)array3;
										text = "Link";
										if (!flag14)
										{
											Transform transform2 = gameObject3.transform;
											Transform parent = gameObject.transform;
											bool flag15 = (object)transform2 == null;
											num2 = unchecked((nint)null);
											url2 = (string)(object)array3;
											text = null;
											if (!flag15)
											{
												transform2.SetParent(parent, worldPositionStays: false);
												LayoutElement layoutElement = gameObject3.AddComponent<LayoutElement>();
												bool flag16 = (object)layoutElement == null;
												num2 = unchecked((nint)null);
												url2 = null;
												text = (string)0;
												if (!flag16)
												{
													layoutElement.preferredWidth = 460f;
													nint num4 = (nint)layoutElement;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1010 @ r8_v22 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
													url2 = (string)0;
													layoutElement.preferredHeight = 66f;
													Image image = gameObject3.AddComponent<Image>();
													float num5 = 16718396f / 255f;
													float num6 = 65306f / 255f;
													float num7 = 255f / 255f;
													bool flag17 = (object)image == null;
													float num8 = 110f / 255f;
													num2 = unchecked((nint)null);
													text = (string)16718396;
													if (!flag17)
													{
														nint num9 = (nint)image;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1030 @ r8_v24 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
														url2 = (string)0;
														float num10 = default;
														image.color = (Color)(&num10);
														Button button = gameObject3.AddComponent<Button>();
														bool flag18 = (object)button == null;
														float num11 = default;
														num8 = num11;
														num2 = unchecked((nint)null);
														text = (string)0;
														if (!flag18)
														{
															button.targetGraphic = image;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F459D0]");
															num6 = 0f;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
															num5 = 0f;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44AB0]");
															num8 = 0f;
															ColorBlock colorBlock = default;
															button.colors = (ColorBlock)(&colorBlock);
															UnityAction call = () =>
															{
																Application.OpenURL(CS_0024_003C_003E8__locals4.url);
															};
															bool flag19 = button.onClick == null;
															num2 = unchecked((nint)null);
															url2 = (string)0;
															text = (string)(object)CS_0024_003C_003E8__locals4;
															if (!flag19)
															{
																button.onClick.AddListener(call);
																Type[] array4 = new Type[1];
																Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																bool flag20 = array4 == null;
																num2 = unchecked((nint)null);
																url2 = null;
																text = null;
																if (!flag20)
																{
																	bool flag21 = (object)typeFromHandle4 == null;
																	text2 = null;
																	typeFromHandle2 = typeof(RectTransform);
																	if (!flag21)
																	{
																		nint num12 = (nint)array4;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1105 @ rdx_v74 (Il2CppClass<System.Type[]>)+40]");
																		text2 = (string)0;
																		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																		object obj3 = default;
																		bool flag22 = obj3 == null;
																		typeFromHandle2 = typeFromHandle4;
																		num2 = unchecked((nint)null);
																		array2 = (Type[])(object)gameObject3;
																		url2 = null;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1105 @ rdx_v74 (Il2CppClass<System.Type[]>)+40]");
																		string text4 = (string)0;
																		Type type3 = typeFromHandle4;
																		if (flag22)
																		{
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																			object obj4 = default;
																			throw obj4;
																		}
																	}
																	bool flag23 = array4.Length <= 0;
																	num2 = unchecked((nint)null);
																	array2 = (Type[])(object)gameObject3;
																	url2 = null;
																	if (flag23)
																	{
																		goto IL_0984;
																	}
																	array4[0] = typeFromHandle4;
																	GameObject gameObject4 = new GameObject("Label", array4);
																	bool flag24 = (object)gameObject4 == null;
																	num2 = unchecked((nint)null);
																	url2 = (string)(object)array4;
																	text = "Label";
																	if (!flag24)
																	{
																		Transform transform3 = gameObject4.transform;
																		bool flag25 = (object)transform3 == null;
																		num2 = unchecked((nint)null);
																		GameObject gameObject5 = gameObject3;
																		url2 = (string)(object)array4;
																		if (!flag25)
																		{
																			bool flag26 = (object)transform3.GetType() != typeof(RectTransform);
																			Transform transform4 = null;
																			if (!flag26)
																			{
																				transform4 = transform3;
																			}
																			bool flag27 = (object)transform4 == null;
																			num2 = unchecked((nint)null);
																			url2 = (string)(object)array4;
																			text = (string)(object)typeof(RectTransform);
																			ex = (NullReferenceException)(object)transform3;
																			if (flag27)
																			{
																				goto IL_0b12;
																			}
																			Transform parent2 = gameObject3.transform;
																			transform4.SetParent(parent2, worldPositionStays: false);
																			((RectTransform)transform4).anchorMin = (Vector2)num11;
																			((RectTransform)transform4).anchorMax = (Vector2)num11;
																			nint num13 = (nint)typeof(Vector2);
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1213 @ rax_v83 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																			nint num14 = 0;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1214 @ rdx_v62 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																			num5 = 0f;
																			((RectTransform)transform4).offsetMax = (Vector2)num11;
																			((RectTransform)transform4).offsetMin = (Vector2)num11;
																			Text text5 = gameObject4.AddComponent<Text>();
																			Font font = CurrentFont();
																			bool flag28 = (object)text5 == null;
																			num8 = num11;
																			num2 = unchecked((nint)null);
																			url2 = null;
																			text = null;
																			if (!flag28)
																			{
																				text5.font = font;
																				text5.fontSize = 28;
																				text5.color = (Color)(&num10);
																				text5.alignment = TextAnchor.MiddleCenter;
																				text5.raycastTarget = false;
																				string text6 = LockerTexts.Get(key);
																				text5.text = text6;
																				return;
																			}
																		}
																		else
																		{
																			Transform transform5 = gameObject5.transform;
																			text = null;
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
			ex = new NullReferenceException();
			goto IL_0b12;
			IL_0b12:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			return;
			IL_0984:
			throw new IndexOutOfRangeException();
		}

		public BuyFullVersionMenu()
		{
			//IL_0014: Expected I4, but got I8
			List<GameObject> links = new List<GameObject>();
			_links = links;
			_lang = -1;
		}

		static BuyFullVersionMenu()
		{
			//IL_0027: Expected VT, but got I4
			DateTime dateTime = new DateTime(2026, 12, 28);
			ReleaseDate = (DateTime)0;
		}
	}
}

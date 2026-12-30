using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using System.Text;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace WRMY.Legal
{
	public class CreditsMenu : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CParseCsv_003Ed__43 : IEnumerable<List<string>>, IEnumerable, IEnumerator<List<string>>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private List<string> _003C_003E2__current;

			private int _003C_003El__initialThreadId;

			private string text;

			public string _003C_003E3__text;

			private StringBuilder _003Ccell_003E5__2;

			private bool _003Cquoted_003E5__3;

			private int _003Ci_003E5__4;

			List<string> IEnumerator<List<string>>.Current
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
			public _003CParseCsv_003Ed__43(int _003C_003E1__state)
			{
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
				int currentManagedThreadId = Environment.CurrentManagedThreadId;
				_003C_003El__initialThreadId = currentManagedThreadId;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_00af: Expected I4, but got I8
				//IL_0015: Expected Obj, but got I4
				//IL_006a: Expected I4, but got I8
				//IL_069c: Expected I4, but got Obj
				//IL_0055: Expected I4, but got I8
				//IL_0345: Expected Obj, but got I4
				//IL_047b: Expected Obj, but got I4
				bool flag = _003C_003E1__state == 0;
				List<string> list2;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_0040;
						}
						_003C_003E1__state = -1;
						return false;
					}
					_003C_003E1__state = -1;
					List<string> list = new List<string>();
					int num = _003Ci_003E5__4 + 1;
					_003Ci_003E5__4 = num;
					list2 = list;
				}
				else
				{
					_003C_003E1__state = -1;
					List<string> list3 = new List<string>();
					StringBuilder stringBuilder = new StringBuilder();
					_003Ccell_003E5__2 = stringBuilder;
					_003Cquoted_003E5__3 = false;
					_003Ci_003E5__4 = 0;
					list2 = list3;
				}
				while (true)
				{
					string text = this.text;
					char c;
					if (this.text != null)
					{
						if (_003Ci_003E5__4 < text.Length)
						{
							c = this.text[_003Ci_003E5__4];
							if (!_003Cquoted_003E5__3)
							{
								if (c == '"')
								{
									int num2 = _003Ci_003E5__4 + 1;
									_003Ci_003E5__4 = num2;
									_003Cquoted_003E5__3 = true;
									continue;
								}
								if (c != ',')
								{
									if (c != '\n')
									{
										if (c != '\r')
										{
											goto IL_01cb;
										}
										string text2 = this.text;
										if (this.text == null)
										{
											goto IL_068e;
										}
										object obj2 = _003Ci_003E5__4 + 1;
										if ((nint)obj2 < text2.Length)
										{
											int index = _003Ci_003E5__4 + 1;
											char c2 = this.text[index];
											if (c2 == '\n')
											{
												int num3 = _003Ci_003E5__4 + 1;
												_003Ci_003E5__4 = num3;
											}
										}
									}
									if (_003Ccell_003E5__2 != null)
									{
										string item = _003Ccell_003E5__2.ToString();
										if (list2 != null)
										{
											list2.Add(item);
											if (_003Ccell_003E5__2 != null)
											{
												_003Ccell_003E5__2.Length = 0;
												_003C_003E2__current = list2;
												_003C_003E1__state = 1;
												return true;
											}
										}
									}
								}
								else if (_003Ccell_003E5__2 != null)
								{
									string item2 = _003Ccell_003E5__2.ToString();
									if (list2 != null)
									{
										list2.Add(item2);
										if (_003Ccell_003E5__2 != null)
										{
											_003Ccell_003E5__2.Length = 0;
											int num4 = _003Ci_003E5__4 + 1;
											_003Ci_003E5__4 = num4;
											continue;
										}
									}
								}
							}
							else
							{
								if (c != '"')
								{
									goto IL_01cb;
								}
								string text3 = this.text;
								if (this.text != null)
								{
									object obj3 = _003Ci_003E5__4 + 1;
									if ((nint)obj3 < text3.Length)
									{
										int index2 = _003Ci_003E5__4 + 1;
										char c3 = this.text[index2];
										if (c3 == '"')
										{
											if (_003Ccell_003E5__2 != null)
											{
												StringBuilder stringBuilder2 = _003Ccell_003E5__2.Append('"');
												int num5 = _003Ci_003E5__4 + 1;
												_003Ci_003E5__4 = num5;
												int num6 = _003Ci_003E5__4 + 1;
												_003Ci_003E5__4 = num6;
												continue;
											}
											goto IL_068e;
										}
									}
									_003Cquoted_003E5__3 = false;
									int num7 = _003Ci_003E5__4 + 1;
									_003Ci_003E5__4 = num7;
									continue;
								}
							}
						}
						else if (_003Ccell_003E5__2 != null)
						{
							int length = _003Ccell_003E5__2.Length;
							if (length <= 0)
							{
								if (list2 == null)
								{
									goto IL_068e;
								}
								if (list2._size <= 0)
								{
									break;
								}
							}
							if (_003Ccell_003E5__2 != null)
							{
								string item3 = _003Ccell_003E5__2.ToString();
								if (list2 != null)
								{
									list2.Add(item3);
									_003C_003E2__current = list2;
									_003C_003E1__state = 2;
									return true;
								}
							}
						}
					}
					goto IL_068e;
					IL_068e:
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
					IL_01cb:
					if (_003Ccell_003E5__2 != null)
					{
						StringBuilder stringBuilder3 = _003Ccell_003E5__2.Append(c);
						int num8 = _003Ci_003E5__4 + 1;
						_003Ci_003E5__4 = num8;
						continue;
					}
					goto IL_068e;
				}
				goto IL_0040;
				IL_0040:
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

			[DebuggerHidden]
			IEnumerator<List<string>> IEnumerable<List<string>>.GetEnumerator()
			{
				_003CParseCsv_003Ed__43 obj;
				if (_003C_003E1__state == -2)
				{
					int currentManagedThreadId = Environment.CurrentManagedThreadId;
					if (_003C_003El__initialThreadId == currentManagedThreadId)
					{
						_003C_003E1__state = 0;
						obj = this;
						goto IL_00cd;
					}
				}
				_003CParseCsv_003Ed__43 obj2 = new _003CParseCsv_003Ed__43(0)
				{
					_003C_003E1__state = 0
				};
				int currentManagedThreadId2 = Environment.CurrentManagedThreadId;
				obj2._003C_003El__initialThreadId = currentManagedThreadId2;
				obj = obj2;
				goto IL_00cd;
				IL_00cd:
				if (obj != null)
				{
					obj.text = _003C_003E3__text;
					return obj;
				}
				return (IEnumerator<List<string>>)new NullReferenceException();
			}

			[DebuggerHidden]
			IEnumerator IEnumerable.GetEnumerator()
			{
				_003CParseCsv_003Ed__43 obj;
				if (_003C_003E1__state == -2)
				{
					int currentManagedThreadId = Environment.CurrentManagedThreadId;
					if (_003C_003El__initialThreadId == currentManagedThreadId)
					{
						_003C_003E1__state = 0;
						obj = this;
						goto IL_00cd;
					}
				}
				_003CParseCsv_003Ed__43 obj2 = new _003CParseCsv_003Ed__43(0)
				{
					_003C_003E1__state = 0
				};
				int currentManagedThreadId2 = Environment.CurrentManagedThreadId;
				obj2._003C_003El__initialThreadId = currentManagedThreadId2;
				obj = obj2;
				goto IL_00cd;
				IL_00cd:
				if (obj != null)
				{
					obj.text = _003C_003E3__text;
					return obj;
				}
				return (IEnumerator)new NullReferenceException();
			}
		}

		private const string SceneName = "StartMenu";

		private const string Res = "Credits/";

		private static readonly string[] LangCodes = new string[5] { "JP", "EN", "KR", "TC", "SC" };

		private static readonly string[] MenuGroups = new string[5] { "KR", "EN", "JP", "CN", "TW" };

		private const float ColumnX = 730f;

		private const float TopY = -20f;

		private const float Step = 62f;

		private static readonly Color32 HeaderColor = (Color32)4282146976L;

		private static readonly string[] HiddenTags = new string[1] { "vocal" };

		private LicenseMenu _license;

		private Button _openButton;

		private Image _normal;

		private Image _highlight;

		private GameObject _panel;

		private Text _title;

		private Text _body;

		private ScrollRect _scroll;

		private RectTransform _content;

		private readonly List<GameObject> _pieces;

		private int _lang;

		private List<string[]> _rows;

		private static int Language
		{
			get
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70D4]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				return PlayerPrefs.GetInt("Language", 0);
			}
		}

		private static float SlotY(int slot)
		{
			float num = (float)slot * 62f;
			return -20f - num;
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
								Transform transform5 = parent2.Find("Credits");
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
								GameObject gameObject2 = new GameObject("Credits", array3);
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
								CreditsMenu creditsMenu = gameObject2.AddComponent<CreditsMenu>();
								bool flag16 = (object)creditsMenu == null;
								obj2 = 0;
								array2 = null;
								if (flag16)
								{
									break;
								}
								creditsMenu.Init(array[(object)transform]);
								return;
							}
						}
						transform = (Transform)(transform + 1);
						transform2 = transform;
						continue;
					}
					Debug.LogWarning("[Credits] LicenseMenu not found in StartMenu.");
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
			if (license.openButton != null)
			{
				GameObject original = license.openButton.gameObject;
				GameObject gameObject = UnityEngine.Object.Instantiate(original, parent, worldPositionStays: false);
				gameObject.name = "CreditsButton";
				Transform transform2 = gameObject.transform;
				Transform transform3 = license.openButton.transform;
				int siblingIndex = transform3.GetSiblingIndex();
				int siblingIndex2 = siblingIndex + 1;
				transform2.SetSiblingIndex(siblingIndex2);
				Button component = gameObject.GetComponent<Button>();
				_openButton = component;
				Button openButton = _openButton;
				openButton.onClick.RemoveAllListeners();
				Button openButton2 = _openButton;
				UnityAction call = Open;
				openButton2.onClick.AddListener(call);
				Transform transform4 = gameObject.transform;
				Transform transform5 = transform4.Find("Nomal");
				Transform transform6 = gameObject.transform;
				Transform transform7 = transform6.Find("Highlight");
				if (transform5 != null)
				{
					Image component2 = transform5.GetComponent<Image>();
					_normal = component2;
				}
				if (transform7 != null)
				{
					Image component3 = transform7.GetComponent<Image>();
					_highlight = component3;
				}
			}
			if (license.panel != null)
			{
				Transform parent2 = base.transform;
				GameObject panel = UnityEngine.Object.Instantiate(license.panel, parent2, worldPositionStays: false);
				_panel = panel;
				_panel.name = "Panel";
				_panel.SetActive(value: false);
				Transform transform8 = _panel.transform;
				Transform transform9 = transform8.Find("Outside");
				Transform transform10 = _panel.transform;
				Transform transform11 = transform10.Find("Window/XButton");
				Transform transform12 = _panel.transform;
				Transform transform13 = transform12.Find("Window/Title");
				Transform transform14 = _panel.transform;
				Transform transform15 = transform14.Find("Window/Scroll");
				Transform transform16 = _panel.transform;
				Transform transform17 = transform16.Find("Window/Scroll/Viewport/Body");
				if (transform9 != null)
				{
					UnityAction action = Close;
					Listen(transform9, action);
				}
				if (transform11 != null)
				{
					UnityAction action2 = Close;
					Listen(transform11, action2);
				}
				if (transform13 != null)
				{
					Text component4 = transform13.GetComponent<Text>();
					_title = component4;
				}
				if (transform15 != null)
				{
					ScrollRect component5 = transform15.GetComponent<ScrollRect>();
					_scroll = component5;
				}
				if (transform17 != null)
				{
					Text component6 = transform17.GetComponent<Text>();
					_body = component6;
					_body.alignment = TextAnchor.UpperCenter;
					_body.supportRichText = true;
					Transform parent3 = transform17.parent;
					BuildContent(parent3);
				}
			}
			Layout(parent);
			Refresh();
		}

		private static void Listen(Transform t, UnityAction action)
		{
			Button component = t.GetComponent<Button>();
			if (component != null)
			{
				component.onClick.RemoveAllListeners();
				component.onClick.AddListener(action);
			}
		}

		private void Layout(Transform canvas)
		{
			//IL_02ca: Expected Obj, but got I4
			//IL_02d3: Expected Obj, but got I4
			//IL_012d: Expected Obj, but got I4
			//IL_01d7: Unknown result type (might be due to invalid IL or missing references)
			//IL_01dc: Expected Obj, but got Unknown
			//IL_015a: Unknown result type (might be due to invalid IL or missing references)
			//IL_015f: Expected I4, but got Unknown
			//IL_0175: Unknown result type (might be due to invalid IL or missing references)
			//IL_017a: Expected Obj, but got Unknown
			Transform t = canvas.Find("LanguageSelector");
			Place(t, 0);
			Transform transform = canvas.Find("Menus");
			string[] array = new string[3] { "NewGame", "Continue", "Settings" };
			if (transform != null)
			{
				string[] menuGroups = MenuGroups;
				object obj = 0;
				object obj2 = 0;
				while ((nint)obj2 < menuGroups.Length)
				{
					Transform transform2 = transform.Find(menuGroups[obj]);
					if (transform2 != null)
					{
						object obj3 = 0;
						while ((nint)obj3 < array.Length)
						{
							Transform t2 = transform2.Find(array[obj3]);
							int slot = obj3 + 1;
							Place(t2, slot);
							obj3++;
						}
						Transform t3 = transform2.Find("Patreon");
						Place(t3, 6);
						Transform t4 = transform2.Find("Exit");
						Place(t4, 7);
					}
					obj++;
					obj2 = obj;
				}
			}
			LicenseMenu license = _license;
			if (license.openButton != null)
			{
				LicenseMenu license2 = _license;
				Transform t5 = license2.openButton.transform;
				Place(t5, 4);
			}
			if (_openButton != null)
			{
				Transform t6 = _openButton.transform;
				Place(t6, 5);
			}
		}

		private static void Place(Transform t, int slot)
		{
			bool flag = (object)t == null;
			UnityEngine.Object obj = null;
			if (!flag)
			{
				bool flag2 = (object)t.GetType() != typeof(RectTransform);
				obj = null;
				if (!flag2)
				{
					obj = t;
				}
			}
			if (obj != null)
			{
				Vector2 anchoredPosition = default;
				((RectTransform)obj).anchoredPosition = anchoredPosition;
			}
		}

		private void BuildContent(Transform viewport)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_007b: Expected I, but got Obj
			//IL_008b: Expected Obj, but got I
			//IL_00b4: Expected VT, but got Obj
			//IL_0125: Expected I, but got Obj
			//IL_012e: Expected Obj, but got I4
			//IL_013f: Expected VT, but got Obj
			//IL_064c: Expected I, but got Obj
			//IL_0655: Expected Obj, but got I4
			//IL_022c: Expected I, but got Obj
			//IL_0235: Expected Obj, but got I4
			//IL_023f: Expected VT, but got Obj
			//IL_0680: Expected I, but got Obj
			//IL_0689: Expected Obj, but got I4
			//IL_0277: Expected I, but got Obj
			//IL_0280: Expected Obj, but got I4
			//IL_0292: Expected VT, but got Obj
			//IL_02cd: Expected I, but got Obj
			//IL_02d6: Expected Obj, but got I4
			//IL_02de: Expected Obj, but got VT
			//IL_02e8: Expected VT, but got Obj
			//IL_0323: Expected I, but got Obj
			//IL_032c: Expected Obj, but got I4
			//IL_0334: Expected Obj, but got VT
			//IL_033e: Expected VT, but got Obj
			//IL_0365: Expected VT, but got Obj
			//IL_06bb: Expected I, but got Obj
			//IL_06db: Expected F4, but got I
			//IL_06f9: Expected I, but got Obj
			//IL_0702: Expected Obj, but got I4
			//IL_070a: Expected Obj, but got I
			//IL_03b6: Expected I, but got Obj
			//IL_03bf: Expected Obj, but got I4
			//IL_03c5: Expected Obj, but got I
			//IL_03cd: Expected VT, but got Obj
			//IL_0463: Expected F4, but got I4
			//IL_0470: Expected I, but got Obj
			//IL_0479: Expected Obj, but got I4
			//IL_047f: Expected Obj, but got I
			//IL_0487: Expected VT, but got Obj
			//IL_04bd: Expected F4, but got I4
			//IL_04ca: Expected I, but got Obj
			//IL_04d3: Expected Obj, but got I4
			//IL_04dc: Expected Obj, but got I4
			//IL_04e6: Expected VT, but got Obj
			//IL_051b: Expected F4, but got I4
			//IL_0528: Expected I, but got Obj
			//IL_0531: Expected Obj, but got I4
			//IL_0540: Expected VT, but got Obj
			//IL_0594: Expected VT, but got Obj
			//IL_05ae: Expected F4, but got I4
			//IL_05bb: Expected I, but got Obj
			//IL_05c4: Expected Obj, but got I4
			Type[] array = new Type[1];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				Type typeFromHandle2 = typeof(RectTransform);
				if (!flag2)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v307 @ rdx_v39 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					typeFromHandle2 = typeFromHandle;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type = default;
						throw type;
					}
				}
				if (array.Length <= 0)
				{
					IndexOutOfRangeException ex = new IndexOutOfRangeException();
					goto IL_0723;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject("Content", array);
				bool flag4 = (object)gameObject == null;
				nint num2 = (nint)array;
				object obj2 = 0;
				text = "Content";
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					if ((object)transform == null)
					{
						_content = null;
						text = null;
					}
					else
					{
						bool flag5 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag5)
						{
							transform2 = transform;
						}
						bool flag6 = (object)transform2 == null;
						num2 = (nint)typeof(RectTransform);
						obj2 = 0;
						if (flag6)
						{
							goto IL_0718;
						}
						_content = (RectTransform)transform2;
						bool flag7 = (object)transform.GetType() != typeof(RectTransform);
						text = null;
						if (!flag7)
						{
							text = (string)(object)transform;
						}
						bool flag8 = text == null;
						num2 = (nint)typeof(RectTransform);
						obj2 = 0;
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						typeFromHandle2 = typeof(RectTransform);
						if (flag8)
						{
							goto IL_0723;
						}
					}
					bool flag9 = (object)_content == null;
					num2 = (nint)typeof(RectTransform);
					obj2 = 0;
					runtimeTypeHandle = (RuntimeTypeHandle)_content;
					if (!flag9)
					{
						_content.SetParent(viewport, worldPositionStays: false);
						bool flag10 = (object)_content == null;
						num2 = unchecked((nint)null);
						obj2 = 0;
						text = (string)(object)viewport;
						runtimeTypeHandle = (RuntimeTypeHandle)_content;
						if (!flag10)
						{
							Vector2 vector = default;
							_content.anchorMin = vector;
							bool flag11 = (object)_content == null;
							Vector2 vector2 = vector;
							num2 = unchecked((nint)null);
							obj2 = 0;
							text = (string)vector;
							runtimeTypeHandle = (RuntimeTypeHandle)_content;
							if (!flag11)
							{
								_content.anchorMax = vector;
								bool flag12 = (object)_content == null;
								vector2 = vector;
								num2 = unchecked((nint)null);
								obj2 = 0;
								text = (string)vector;
								runtimeTypeHandle = (RuntimeTypeHandle)_content;
								if (!flag12)
								{
									_content.pivot = vector;
									runtimeTypeHandle = (RuntimeTypeHandle)_content;
									nint num3 = (nint)typeof(Vector2);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v165 @ rax_v27 (Il2CppClass<UnityEngine.Vector2>)+B8]");
									nint num4 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v148 @ rdx_v21 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
									float num5 = 0f;
									bool flag13 = (object)_content == null;
									vector2 = vector;
									num2 = unchecked((nint)null);
									obj2 = 0;
									text = (string)num4;
									if (!flag13)
									{
										_content.offsetMax = vector;
										_content.offsetMin = vector;
										VerticalLayoutGroup verticalLayoutGroup = gameObject.AddComponent<VerticalLayoutGroup>();
										bool flag14 = (object)verticalLayoutGroup == null;
										vector2 = vector;
										num2 = unchecked((nint)null);
										obj2 = 0;
										text = (string)0;
										runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
										if (!flag14)
										{
											verticalLayoutGroup.childAlignment = TextAnchor.UpperCenter;
											verticalLayoutGroup.childControlWidth = true;
											verticalLayoutGroup.childControlHeight = true;
											verticalLayoutGroup.childForceExpandWidth = true;
											verticalLayoutGroup.childForceExpandHeight = false;
											verticalLayoutGroup.spacing = 0f;
											ContentSizeFitter contentSizeFitter = gameObject.AddComponent<ContentSizeFitter>();
											bool flag15 = (object)contentSizeFitter == null;
											num5 = 0f;
											vector2 = vector;
											num2 = unchecked((nint)null);
											obj2 = 0;
											text = (string)0;
											runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
											if (!flag15)
											{
												contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
												bool flag16 = (object)_body == null;
												num5 = 0f;
												vector2 = vector;
												num2 = unchecked((nint)null);
												obj2 = 0;
												text = (string)2;
												runtimeTypeHandle = (RuntimeTypeHandle)_body;
												if (!flag16)
												{
													GameObject gameObject2 = _body.gameObject;
													bool flag17 = (object)gameObject2 == null;
													num5 = 0f;
													vector2 = vector;
													num2 = unchecked((nint)null);
													obj2 = 0;
													text = null;
													runtimeTypeHandle = (RuntimeTypeHandle)_body;
													if (!flag17)
													{
														gameObject2.SetActive(value: false);
														if (!(_scroll != null))
														{
															return;
														}
														runtimeTypeHandle = (RuntimeTypeHandle)_scroll;
														bool flag18 = (object)_scroll == null;
														num5 = 0f;
														vector2 = vector;
														num2 = unchecked((nint)null);
														obj2 = 0;
														text = null;
														if (!flag18)
														{
															_ = _content;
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
			IL_0718:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			return;
			IL_0723:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_0718;
		}

		private void AddTextPiece(StringBuilder sb)
		{
			//IL_0196: Expected I, but got Obj
			if (sb.Length == 0)
			{
				return;
			}
			bool flag = _content != null;
			Component body = _body;
			if (flag)
			{
				GameObject original = _body.gameObject;
				GameObject gameObject = UnityEngine.Object.Instantiate(original, _content, worldPositionStays: false);
				gameObject.name = "Text";
				ContentSizeFitter component = gameObject.GetComponent<ContentSizeFitter>();
				if (component != null)
				{
					UnityEngine.Object.Destroy(component);
				}
				Text component2 = gameObject.GetComponent<Text>();
				string text = sb.ToString();
				string text2 = text.TrimEnd('\n');
				component2.text = text2;
				gameObject.SetActive(value: true);
				_pieces.Add(gameObject);
			}
			else
			{
				string text3 = sb.ToString();
				string text4 = text3.TrimEnd('\n');
				nint num = (nint)body;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v304 @ r8_v5 (Il2CppClass<UnityEngine.Component>)+5E8] (should have been resolved before IL gen)");
			}
			sb.Length = 0;
		}

		private unsafe void AddPicture(string path)
		{
			//IL_0689: Expected Obj, but got I
			//IL_068e: Expected VT, but got Obj
			//IL_008a: Expected VT, but got Obj
			//IL_00b5: Expected VT, but got Obj
			//IL_016e: Expected Obj, but got I4
			//IL_0187: Expected VT, but got Obj
			//IL_00e8: Expected I, but got Obj
			//IL_00f8: Expected Obj, but got I
			//IL_011e: Expected VT, but got Obj
			//IL_01ba: Expected Obj, but got I4
			//IL_01cf: Expected VT, but got Obj
			//IL_021b: Expected Obj, but got I4
			//IL_0226: Expected Obj, but got I
			//IL_022e: Expected VT, but got Obj
			//IL_0264: Expected I, but got Obj
			//IL_0274: Expected Obj, but got I
			//IL_02a7: Expected Obj, but got I4
			//IL_02ad: Expected Obj, but got I
			//IL_02b5: Expected VT, but got Obj
			//IL_02e8: Expected Obj, but got I4
			//IL_02fd: Expected VT, but got Ref
			//IL_032d: Expected I, but got Obj
			//IL_033d: Expected Obj, but got I
			//IL_036c: Expected Obj, but got I4
			//IL_037e: Expected VT, but got Obj
			//IL_03bd: Expected VT, but got Obj
			//IL_03e1: Expected Obj, but got I4
			//IL_03e7: Expected Obj, but got I
			//IL_03fa: Expected VT, but got Obj
			//IL_04d8: Expected Obj, but got I4
			//IL_04f1: Expected VT, but got Obj
			//IL_042d: Expected I, but got Obj
			//IL_043d: Expected Obj, but got I
			//IL_0452: Expected Obj, but got I
			//IL_0472: Expected Obj, but got I4
			//IL_0478: Expected Obj, but got I
			//IL_052c: Expected Obj, but got I4
			//IL_0541: Expected VT, but got Obj
			//IL_0595: Expected Obj, but got I4
			//IL_05a0: Expected Obj, but got I
			//IL_05a8: Expected VT, but got Obj
			//IL_05be: Expected I, but got Obj
			//IL_05ce: Expected Obj, but got I
			//IL_05de: Expected Obj, but got I
			//IL_060f: Expected Obj, but got I4
			//IL_0619: Expected VT, but got Obj
			string text = default;
			bool flag = text == null;
			IntPtr intPtr = default;
			Type[] array = (Type[])(nint)intPtr;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)this;
			if (!flag)
			{
				string path2 = text.Trim();
				Sprite sprite = Resources.Load<Sprite>(path2);
				if (!(sprite != null))
				{
					string message = "[Credits] Missing Resources/" + text + ".png";
					Debug.LogWarning(message);
					return;
				}
				if (!(_content != null))
				{
					return;
				}
				Type[] array2 = new Type[1];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag2 = array2 == null;
				array = null;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
				if (!flag2)
				{
					if ((object)typeFromHandle != null)
					{
						nint num = (nint)array2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v602 @ rdx_v41 (Il2CppClass<System.Type[]>)+40]");
						text = (string)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj = default;
						bool flag3 = obj == null;
						array = null;
						runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
						if (flag3)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							List<GameObject> list = default;
							throw list;
						}
					}
					array2[0] = typeFromHandle;
					GameObject gameObject = new GameObject("Picture", array2);
					bool flag4 = (object)gameObject == null;
					object obj2 = 0;
					array = array2;
					text = "Picture";
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform = gameObject.transform;
						bool flag5 = (object)transform == null;
						obj2 = 0;
						array = array2;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							transform.SetParent(_content, worldPositionStays: false);
							Image image = gameObject.AddComponent<Image>();
							bool flag6 = (object)image == null;
							obj2 = 0;
							array = null;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag6)
							{
								image.sprite = sprite;
								image.preserveAspect = true;
								nint num2 = (nint)image;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v627 @ r8_v13 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
								array = (Type[])0;
								image.raycastTarget = false;
								LayoutElement layoutElement = gameObject.AddComponent<LayoutElement>();
								bool flag7 = (object)sprite == null;
								obj2 = 0;
								text = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag7)
								{
									Rect rect = sprite.rect;
									bool flag8 = (object)layoutElement == null;
									obj2 = 0;
									array = null;
									text = (string)(object)sprite;
									object obj3 = default;
									runtimeTypeHandle = (RuntimeTypeHandle)(&obj3);
									if (!flag8)
									{
										float preferredHeight = default;
										layoutElement.preferredHeight = preferredHeight;
										Rect rect2 = sprite.rect;
										nint num3 = (nint)layoutElement;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v643 @ r8_v19 (Il2CppClass<UnityEngine.UI.LayoutElement>)+360]");
										array = (Type[])0;
										float num4 = default;
										layoutElement.minHeight = num4;
										bool flag9 = _pieces == null;
										float num5 = num4;
										obj2 = 0;
										text = (string)(object)sprite;
										runtimeTypeHandle = (RuntimeTypeHandle)_pieces;
										if (!flag9)
										{
											_pieces.Add(gameObject);
											Type[] array3 = new Type[1];
											Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
											bool flag10 = array3 == null;
											num5 = num4;
											obj2 = 0;
											array = (Type[])0;
											text = null;
											runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
											if (!flag10)
											{
												if ((object)typeFromHandle2 != null)
												{
													nint num6 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v663 @ rdx_v39 (Il2CppClass<System.Type[]>)+40]");
													GameObject gameObject2 = (GameObject)0;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v663 @ rdx_v39 (Il2CppClass<System.Type[]>)+40]");
													((List<GameObject>)(object)typeFromHandle2).Add((GameObject)0);
													object obj4 = default;
													bool flag11 = obj4 == null;
													num5 = num4;
													obj2 = 0;
													array = (Type[])0;
													List<GameObject> list2 = (List<GameObject>)(object)typeFromHandle2;
													if (flag11)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														object obj5 = default;
														throw obj5;
													}
												}
												array3[0] = typeFromHandle2;
												GameObject gameObject3 = new GameObject("Space", array3);
												bool flag12 = (object)gameObject3 == null;
												num5 = num4;
												obj2 = 0;
												array = array3;
												text = "Space";
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
												if (!flag12)
												{
													Transform transform2 = gameObject3.transform;
													bool flag13 = (object)transform2 == null;
													num5 = num4;
													obj2 = 0;
													array = array3;
													text = null;
													runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
													if (!flag13)
													{
														transform2.SetParent(_content, worldPositionStays: false);
														LayoutElement layoutElement2 = gameObject3.AddComponent<LayoutElement>();
														bool flag14 = (object)layoutElement2 == null;
														num5 = num4;
														obj2 = 0;
														array = null;
														text = (string)0;
														runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
														if (!flag14)
														{
															nint num7 = (nint)layoutElement2;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v682 @ r8_v24 (Il2CppClass<UnityEngine.UI.LayoutElement>)+398]");
															text = (string)0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v682 @ r8_v24 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
															array = (Type[])0;
															layoutElement2.preferredHeight = 10f;
															bool flag15 = _pieces == null;
															num5 = 10f;
															obj2 = 0;
															runtimeTypeHandle = (RuntimeTypeHandle)_pieces;
															if (!flag15)
															{
																_pieces.Add(gameObject3);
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
			}
			throw new NullReferenceException();
		}

		private void Update()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70D4]");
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
			//IL_08f8: Expected I, but got Obj
			//IL_0954: Expected I, but got Obj
			//IL_00bd: Expected Obj, but got I
			//IL_00e8: Expected I, but got Obj
			//IL_0139: Expected Obj, but got I
			//IL_04b0: Expected Obj, but got I4
			//IL_04bd: Expected I, but got Obj
			//IL_01c7: Expected Obj, but got I4
			//IL_01d6: Expected I, but got Obj
			//IL_03ae: Expected Obj, but got I4
			//IL_03bd: Expected I, but got Obj
			//IL_0216: Expected Obj, but got I4
			//IL_0223: Expected I, but got Obj
			//IL_0261: Expected Obj, but got I4
			//IL_026e: Expected I, but got Obj
			//IL_02b2: Expected Obj, but got I4
			//IL_02c8: Expected I, but got Obj
			//IL_057d: Expected Obj, but got I4
			//IL_058a: Expected I, but got Obj
			//IL_0627: Expected Obj, but got I4
			//IL_0636: Expected I, but got Obj
			//IL_0429: Expected Obj, but got I4
			//IL_043b: Expected I, but got Obj
			//IL_086c: Expected Obj, but got I4
			//IL_087b: Expected I, but got Obj
			//IL_0762: Expected I, but got Obj
			//IL_07ea: Expected Obj, but got I4
			//IL_07f9: Expected I, but got Obj
			//IL_0a6e: Expected Obj, but got I4
			//IL_06b3: Expected Obj, but got I4
			//IL_0999: Expected Obj, but got I4
			//IL_09af: Expected I, but got Obj
			//IL_0a46: Expected I, but got Obj
			//IL_06e4: Expected Obj, but got I4
			//IL_0726: Expected I, but got Obj
			//IL_074b: Expected I, but got Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70D4]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			nint num2 = (nint)typeof(CreditsMenu);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v76 @ rcx_v5 (Il2CppClass<WRMY.Legal.CreditsMenu>)+B8]");
			nint num3 = 0;
			string[] langCodes = LangCodes;
			bool flag = LangCodes == null;
			int num4 = num;
			object obj;
			Image normal;
			if (!flag)
			{
				if (num >= 0)
				{
					int num5 = langCodes.Length - 1;
					bool flag2 = num <= num5;
					num4 = num;
					if (!flag2)
					{
						num4 = num5;
					}
				}
				else
				{
					num4 = 0;
				}
				normal = _normal;
				_lang = num4;
				num3 = (nint)LangCodes;
				if (LangCodes != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v379 @ rdx_v3 (Il2CppStaticFields<WRMY.Legal.CreditsMenu>)+20+v380 @ r8_v3 (System.Int32)*8]");
					string path = "Credits/Credits_" + (string)0;
					SetSprite(_normal, path);
					normal = _highlight;
					num3 = (nint)LangCodes;
					bool flag3 = LangCodes == null;
					num4 = 0;
					if (!flag3)
					{
						int lang = _lang;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v379 @ rdx_v3 (Il2CppStaticFields<WRMY.Legal.CreditsMenu>)+20+v436 @ rax_v18 (System.Int32)*8]");
						string path2 = "Credits/Credits_" + (string)0 + "2";
						SetSprite(_highlight, path2);
						if (!(_normal != null) || !(_openButton != null))
						{
							goto IL_09e0;
						}
						bool flag4 = (object)_openButton == null;
						obj = 0;
						normal = (Image)(object)_openButton;
						num3 = unchecked((nint)null);
						num4 = 0;
						if (!flag4)
						{
							Transform transform = _openButton.transform;
							bool flag5 = (object)_normal == null;
							obj = 0;
							normal = (Image)(object)transform;
							num3 = unchecked((nint)null);
							num4 = 0;
							if (!flag5)
							{
								RectTransform rectTransform = _normal.rectTransform;
								bool flag6 = (object)rectTransform == null;
								obj = 0;
								normal = (Image)(object)transform;
								num3 = unchecked((nint)null);
								num4 = 0;
								if (!flag6)
								{
									Vector2 sizeDelta = rectTransform.sizeDelta;
									bool flag7 = (object)transform == null;
									Vector2 vector = sizeDelta;
									obj = 0;
									normal = (Image)(object)transform;
									num3 = (nint)typeof(RectTransform);
									num4 = 0;
									if (!flag7)
									{
										bool flag8 = (object)transform.GetType() != typeof(RectTransform);
										Transform transform2 = null;
										if (!flag8)
										{
											transform2 = transform;
										}
										bool flag9 = (object)transform2 == null;
										vector = sizeDelta;
										obj = 0;
										normal = (Image)(object)transform;
										num3 = (nint)typeof(RectTransform);
										num4 = 0;
										if (!flag9)
										{
											bool flag10 = (object)transform.GetType() != typeof(RectTransform);
											RectTransform rectTransform2 = null;
											if (!flag10)
											{
												rectTransform2 = (RectTransform)transform;
											}
											rectTransform2.sizeDelta = sizeDelta;
											vector = sizeDelta;
											goto IL_09e0;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
										throw new IndexOutOfRangeException();
									}
								}
							}
						}
					}
				}
			}
			goto IL_08c6;
			IL_09e0:
			if (_lang != 4 || !(_license != null))
			{
				goto IL_0464;
			}
			LicenseMenu license = _license;
			bool flag11 = (object)_license == null;
			obj = 0;
			normal = (Image)(object)_license;
			num3 = unchecked((nint)null);
			num4 = 0;
			UnityEngine.Object obj2;
			if (!flag11)
			{
				if (!(license.simplifiedChineseFont != null))
				{
					goto IL_0464;
				}
				LicenseMenu license2 = _license;
				bool flag12 = (object)_license == null;
				obj = 0;
				normal = (Image)(object)license.simplifiedChineseFont;
				num3 = unchecked((nint)null);
				num4 = 0;
				if (!flag12)
				{
					obj2 = license2.simplifiedChineseFont;
					goto IL_05b8;
				}
			}
			goto IL_08c6;
			IL_08c6:
			throw new NullReferenceException();
			IL_05b8:
			if (_title != null)
			{
				if (obj2 != null)
				{
					bool flag13 = (object)_title == null;
					obj = 0;
					normal = (Image)(object)_title;
					num3 = unchecked((nint)null);
					num4 = 0;
					if (flag13)
					{
						goto IL_08c6;
					}
					_title.font = (Font)obj2;
				}
				string[] array = FindRow("window");
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70E5]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				string text;
				if (array != null)
				{
					object obj3 = _lang + 1;
					if ((nint)obj3 < array.Length)
					{
						object obj4 = _lang + 1;
						text = array[obj4];
					}
					else
					{
						text = "";
					}
					bool flag14 = string.IsNullOrEmpty(text);
					bool flag15 = !flag14;
					num3 = unchecked((nint)null);
					if (!flag15)
					{
						bool flag16 = array.Length <= 1;
						num3 = unchecked((nint)null);
						if (!flag16)
						{
							text = array[1];
							num3 = unchecked((nint)null);
						}
					}
				}
				else
				{
					text = "";
					num3 = unchecked((nint)"window");
				}
				bool flag17 = (object)_title == null;
				obj = 0;
				normal = (Image)(object)array;
				num4 = 0;
				if (flag17)
				{
					goto IL_08c6;
				}
				_title.text = text;
			}
			if (_body != null && obj2 != null)
			{
				bool flag18 = (object)_body == null;
				obj = 0;
				normal = (Image)(object)_body;
				num3 = unchecked((nint)null);
				num4 = 0;
				if (flag18)
				{
					goto IL_08c6;
				}
				_body.font = (Font)obj2;
			}
			if (!(_panel != null))
			{
				return;
			}
			bool flag19 = (object)_panel == null;
			obj = 0;
			normal = (Image)(object)_body;
			num3 = unchecked((nint)null);
			num4 = 0;
			if (!flag19)
			{
				if (_panel.activeSelf)
				{
					FillBody();
				}
				return;
			}
			goto IL_08c6;
			IL_0464:
			LocalizationFonts localizationFonts = Resources.Load<LocalizationFonts>("Localization/LocalizationFonts");
			bool flag20 = localizationFonts != null;
			obj2 = null;
			if (flag20)
			{
				bool flag21 = (object)localizationFonts == null;
				obj = 0;
				normal = (Image)(object)localizationFonts;
				num3 = unchecked((nint)null);
				num4 = 0;
				if (flag21)
				{
					goto IL_08c6;
				}
				bool flag22 = localizationFonts.fonts == null;
				obj2 = null;
				if (!flag22)
				{
					Font[] fonts = localizationFonts.fonts;
					bool flag23 = fonts.Length < 4;
					obj2 = null;
					if (!flag23)
					{
						if (_lang == 0)
						{
							obj2 = fonts[0];
						}
						else
						{
							bool flag24 = fonts == null;
							obj = 0;
							normal = (Image)(object)localizationFonts;
							num3 = unchecked((nint)null);
							num4 = 0;
							if (flag24)
							{
								goto IL_08c6;
							}
							obj2 = fonts[3];
						}
					}
				}
			}
			goto IL_05b8;
		}

		public void Open()
		{
			if (_panel != null)
			{
				Refresh();
				FillBody();
				_panel.SetActive(value: true);
				if (_scroll != null)
				{
					Canvas.ForceUpdateCanvases();
					_scroll.verticalNormalizedPosition = 1f;
				}
			}
		}

		public void Close()
		{
			if (_panel != null)
			{
				_panel.SetActive(value: false);
			}
		}

		private static void SetSprite(Image image, string path)
		{
			//IL_0064: Expected I, but got Obj
			//IL_0074: Expected Obj, but got I
			//IL_0084: Expected Obj, but got I
			if (image != null)
			{
				Sprite sprite = Resources.Load<Sprite>(path);
				if (sprite != null)
				{
					image.sprite = sprite;
					nint num = (nint)image;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v186 @ rdx_v8 (Il2CppClass<UnityEngine.UI.Image>)+408]");
					object obj = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v186 @ rdx_v8 (Il2CppClass<UnityEngine.UI.Image>)+410]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v136 @ rax_v14 (should have been resolved before IL gen)");
				}
				string message = "[Credits] Missing Resources/" + path + ".png";
				Debug.LogWarning(message);
			}
		}

		private Font BodyFont()
		{
			if (_lang != 4 || !(_license != null))
			{
				goto IL_00c0;
			}
			LicenseMenu license = _license;
			if ((object)_license != null)
			{
				if (!(license.simplifiedChineseFont != null))
				{
					goto IL_00c0;
				}
				LicenseMenu license2 = _license;
				if ((object)_license != null)
				{
					return license2.simplifiedChineseFont;
				}
			}
			goto IL_01db;
			IL_01db:
			return (Font)(object)new NullReferenceException();
			IL_00c0:
			LocalizationFonts localizationFonts = Resources.Load<LocalizationFonts>("Localization/LocalizationFonts");
			if (localizationFonts != null)
			{
				if ((object)localizationFonts == null)
				{
					goto IL_01db;
				}
				if (localizationFonts.fonts != null)
				{
					Font[] fonts = localizationFonts.fonts;
					if (fonts.Length >= 4)
					{
						if (_lang == 0)
						{
							return fonts[0];
						}
						if (fonts != null)
						{
							return fonts[3];
						}
						goto IL_01db;
					}
				}
			}
			return null;
		}

		private unsafe void FillBody()
		{
			//IL_011c: Expected Obj, but got I
			//IL_0184: Expected VT, but got Ref
			//IL_01f1: Expected Obj, but got I
			//IL_0866: Expected VT, but got Ref
			if (!(_body != null))
			{
				return;
			}
			bool flag = _pieces == null;
			UnityEngine.Object body = _body;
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
				body = (UnityEngine.Object)(object)_pieces;
				if (_pieces != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v227 @ rcx_v25 (UnityEngine.Object)+1C]");
					_ = (nint)0 + (nint)1;
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v227 @ rcx_v25 (UnityEngine.Object)+18]");
					if ((nint)0 > (nint)0)
					{
						IntPtr cachedPtr = body.m_CachedPtr;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v227 @ rcx_v25 (UnityEngine.Object)+18]");
						Array.Clear((Array)(nint)cachedPtr, 0, 0);
					}
					StringBuilder stringBuilder = new StringBuilder();
					List<string[]> list = Rows();
					bool flag2 = list == null;
					body = this;
					if (!flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						List<object>.Enumerator enumerator2 = default;
						List<object>.Enumerator enumerator4 = default;
						while (true)
						{
							if (enumerator2.MoveNext())
							{
								bool flag3 = (object)obj == null;
								List<object>.Enumerator enumerator3 = (List<object>.Enumerator)(&enumerator2);
								if (!flag3)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v351 @ stack_-88 (UnityEngine.Object)+18]");
									if ((nint)0 > (nint)0)
									{
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v351 @ stack_-88 (UnityEngine.Object)+20]");
										if ((nint)0 != 0)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v351 @ stack_-88 (UnityEngine.Object)+20]");
											string text = ((string)0).Trim();
											if (text != null)
											{
												int num = text.IndexOf('|');
												bool flag4 = num < 0;
												string text2 = text;
												if (!flag4)
												{
													int startIndex = num + 1;
													string text3 = text.Substring(startIndex);
													if (text3 == null)
													{
														throw new NullReferenceException();
													}
													string value = text3.Trim();
													int num2 = Array.IndexOf((object[])HiddenTags, (object)value);
													if (num2 >= 0)
													{
														continue;
													}
													string text4 = text.Substring(0, num);
													if (text4 == null)
													{
														break;
													}
													string text5 = text4.Trim();
													text2 = text5;
												}
												string text6 = Cell((string[])(object)obj);
												switch (text2)
												{
												case "image":
													AddTextPiece(stringBuilder);
													AddPicture(text6);
													break;
												case "title":
													if (stringBuilder != null)
													{
														StringBuilder stringBuilder13 = stringBuilder.Append("<size=40><b>");
														if (stringBuilder13 != null)
														{
															StringBuilder stringBuilder14 = stringBuilder13.Append(text6);
															if (stringBuilder14 != null)
															{
																StringBuilder stringBuilder15 = stringBuilder14.Append("</b></size>\n");
																break;
															}
															throw new NullReferenceException();
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												case "header":
													if (stringBuilder != null)
													{
														StringBuilder stringBuilder8 = stringBuilder.Append("<size=22><color=#");
														string value2 = ColorUtility.ToHtmlStringRGB((Color)(&enumerator4));
														if (stringBuilder8 != null)
														{
															StringBuilder stringBuilder9 = stringBuilder8.Append(value2);
															if (stringBuilder9 != null)
															{
																StringBuilder stringBuilder10 = stringBuilder9.Append(">");
																if (stringBuilder10 != null)
																{
																	StringBuilder stringBuilder11 = stringBuilder10.Append(text6);
																	if (stringBuilder11 != null)
																	{
																		StringBuilder stringBuilder12 = stringBuilder11.Append("</color></size>\n");
																		break;
																	}
																	throw new NullReferenceException();
																}
																throw new NullReferenceException();
															}
															throw new NullReferenceException();
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												case "line":
													if (stringBuilder != null)
													{
														StringBuilder stringBuilder6 = stringBuilder.Append(text6);
														if (stringBuilder6 != null)
														{
															StringBuilder stringBuilder7 = stringBuilder6.Append('\n');
															break;
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												case "gap":
													if (stringBuilder != null)
													{
														StringBuilder stringBuilder5 = stringBuilder.Append('\n');
														break;
													}
													throw new NullReferenceException();
												case "small":
													if (stringBuilder != null)
													{
														StringBuilder stringBuilder2 = stringBuilder.Append("<size=20>");
														if (stringBuilder2 != null)
														{
															StringBuilder stringBuilder3 = stringBuilder2.Append(text6);
															if (stringBuilder3 != null)
															{
																StringBuilder stringBuilder4 = stringBuilder3.Append("</size>\n");
																break;
															}
															throw new NullReferenceException();
														}
														throw new NullReferenceException();
													}
													throw new NullReferenceException();
												}
												continue;
											}
											throw new NullReferenceException();
										}
										throw new NullReferenceException();
									}
									throw new IndexOutOfRangeException();
								}
								throw new NullReferenceException();
							}
							((List<string[]>.Enumerator*)(&enumerator2))->Dispose();
							AddTextPiece(stringBuilder);
							return;
						}
						throw new NullReferenceException();
					}
				}
			}
			throw new NullReferenceException();
		}

		private string Cell(string[] row)
		{
			//IL_0043: Expected Obj, but got I4
			//IL_0074: Expected Obj, but got I4
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A70E5]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (row != null)
			{
				object obj = _lang + 1;
				string text;
				if ((nint)obj < row.Length)
				{
					object obj2 = _lang + 1;
					if ((nint)obj2 >= row.Length)
					{
						goto IL_011a;
					}
					text = row[obj2];
				}
				else
				{
					text = "";
				}
				if (string.IsNullOrEmpty(text) && row.Length > 1)
				{
					if (row.Length <= 1)
					{
						goto IL_011a;
					}
					text = row[1];
				}
				return text;
			}
			return "";
			IL_011a:
			return (string)(object)new IndexOutOfRangeException();
		}

		private unsafe string[] FindRow(string kind)
		{
			//IL_002c: Expected VT, but got Ref
			//IL_0056: Expected VT, but got Ref
			List<string[]> list = Rows();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
			List<object>.Enumerator enumerator = default;
			string[] array = default;
			while (true)
			{
				if (enumerator.MoveNext())
				{
					bool flag = array == null;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (!flag)
					{
						bool flag2 = array.Length <= 0;
						enumerator2 = (List<object>.Enumerator)(&enumerator);
						if (!flag2)
						{
							if (array[0] == null)
							{
								break;
							}
							string text = array[0].Trim();
							if (text == kind)
							{
								((List<string[]>.Enumerator*)(&enumerator))->Dispose();
								return array;
							}
							continue;
						}
						throw new IndexOutOfRangeException();
					}
					throw new NullReferenceException();
				}
				((List<string[]>.Enumerator*)(&enumerator))->Dispose();
				return null;
			}
			throw new NullReferenceException();
		}

		private unsafe List<string[]> Rows()
		{
			//IL_0425: Expected I4, but got I8
			//IL_00e6: Expected Obj, but got Ref
			//IL_00ef: Expected Obj, but got I4
			//IL_014a: Expected I, but got Obj
			//IL_01d5: Expected Obj, but got I4
			//IL_0182: Expected Obj, but got I
			//IL_018b: Expected Obj, but got I4
			//IL_0343: Expected I, but got Obj
			//IL_034c: Expected Obj, but got I4
			//IL_0315: Expected Obj, but got I
			//IL_031e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0323: Expected Obj, but got Unknown
			//IL_032b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0330: Expected Obj, but got Unknown
			//IL_0199: Unknown result type (might be due to invalid IL or missing references)
			//IL_019e: Expected Obj, but got Unknown
			//IL_0224: Expected I, but got Obj
			//IL_02b0: Expected I, but got Obj
			//IL_02ed: Expected I, but got Obj
			if (_rows == null)
			{
				List<string[]> rows = new List<string[]>();
				_rows = rows;
				TextAsset textAsset = Resources.Load<TextAsset>("Credits/Credits");
				if (textAsset != null)
				{
					if ((object)textAsset != null)
					{
						string text = textAsset.text;
						if (text != null)
						{
							string text2 = text.TrimStart('\ufeff');
							_003CParseCsv_003Ed__43 obj = new _003CParseCsv_003Ed__43(0);
							obj._003C_003E1__state = -2;
							int currentManagedThreadId = Environment.CurrentManagedThreadId;
							obj._003C_003El__initialThreadId = currentManagedThreadId;
							obj._003C_003E3__text = text2;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							string text3 = default;
							object obj2 = (object)(&text3);
							object obj3 = 1;
							string text4 = null;
							object obj4 = default;
							List<string> list = default;
							object obj13 = default;
							while (true)
							{
								object obj5;
								object obj12;
								if (text3 != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
									if (obj4 == null)
									{
										break;
									}
									bool flag = text3 == null;
									text4 = null;
									if (!flag)
									{
										nint num = (nint)text3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v342 @ r10_v6 (Il2CppClass<System.String>)+12E]");
										if ((nint)0 >= (nint)0)
										{
											goto IL_01c2;
										}
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v342 @ r10_v6 (Il2CppClass<System.String>)+B0]");
										obj5 = 0;
										object obj6 = 0;
										while (true)
										{
											object obj7 = obj6 + obj6;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v347 @ r8_v12+v510 @ rcx_v40*8]");
											if (0 == (nint)typeof(IEnumerator<List<string>>))
											{
												break;
											}
											obj6++;
											object obj8 = obj6;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v342 @ r10_v6 (Il2CppClass<System.String>)+12E]");
											if ((nint)obj8 < 0)
											{
												continue;
											}
											goto IL_01c2;
										}
										object obj9 = obj6 + obj6;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v347 @ r8_v12+8+v564 @ rcx_v42*8]");
										object obj10 = (nint)0 << 4;
										object obj11 = obj10 + 312;
										obj12 = obj11 + num;
										goto IL_0492;
									}
									throw new NullReferenceException();
								}
								throw new NullReferenceException();
								IL_0492:
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v569 @ rdx_v20] (should have been resolved before IL gen)");
								if (obj3 == null)
								{
									if (list == null)
									{
										throw new NullReferenceException();
									}
									bool flag2 = list._size <= 0;
									nint num2 = (nint)typeof(IEnumerator<List<string>>);
									if (!flag2)
									{
										string text5 = list[0];
										if (text5 == null)
										{
											throw new NullReferenceException();
										}
										string text6 = text5.Trim();
										if (text6 == null)
										{
											throw new NullReferenceException();
										}
										bool flag3 = text6.Length <= 0;
										num2 = (nint)typeof(IEnumerator<List<string>>);
										if (!flag3)
										{
											string[] item = list.ToArray();
											_rows.Add(item);
											num2 = (nint)typeof(IEnumerator<List<string>>);
										}
									}
								}
								else
								{
									nint num2 = (nint)typeof(IEnumerator<List<string>>);
									obj3 = 0;
								}
								continue;
								IL_01c2:
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
								obj5 = 0;
								obj12 = obj13;
								goto IL_0492;
							}
							if (obj2 != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
							}
							goto IL_0396;
						}
					}
					return (List<string[]>)(object)new NullReferenceException();
				}
				Debug.LogWarning("[Credits] Missing Resources/Credits/Credits.csv");
			}
			goto IL_0396;
			IL_0396:
			return _rows;
		}

		[IteratorStateMachine(typeof(_003CParseCsv_003Ed__43))]
		private static IEnumerable<List<string>> ParseCsv(string text)
		{
			//IL_0045: Expected I4, but got I8
			_003CParseCsv_003Ed__43 obj = new _003CParseCsv_003Ed__43(0);
			obj._003C_003E1__state = -2;
			int currentManagedThreadId = Environment.CurrentManagedThreadId;
			obj._003C_003El__initialThreadId = currentManagedThreadId;
			obj._003C_003E3__text = text;
			return obj;
		}

		public CreditsMenu()
		{
			//IL_0014: Expected I4, but got I8
			List<GameObject> pieces = new List<GameObject>();
			_pieces = pieces;
			_lang = -1;
		}

		static CreditsMenu()
		{
			//IL_0109: Expected VT, but got I8
		}
	}
}

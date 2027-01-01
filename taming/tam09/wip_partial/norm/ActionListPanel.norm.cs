using System;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

using Object = UnityEngine.Object;
public class ActionListPanel : MonoBehaviour
{
	public struct CustomEntry
	{
		public string key;

		public bool interactable;

		public Action onClick;

		public Action onPress;

		public Action onRelease;

		public bool spaceBefore;

		public string suffix;
	}

	[CompilerGenerated]
	private static ActionListPanel _003CInstance_003Ek__BackingField;

	[Header("References")]
	[SerializeField]
	private BodyPoseController bodyPoseController;

	[SerializeField]
	private GameObject content;

	[SerializeField]
	private Transform entryContainer;

	[SerializeField]
	private ActionEntryButton entryPrefab;

	[Header("Header Style")]
	[SerializeField]
	private int headerFontSize = 30;

	[SerializeField]
	private int levelFontSize = 18;

	[SerializeField]
	private float headerWidth = 370f;

	[SerializeField]
	private float headerSpacing = 14f;

	[SerializeField]
	private Color partNameColor;

	[SerializeField]
	private Color levelColor;

	[SerializeField]
	private Vector2 gaugeSize;

	[SerializeField]
	private Color gaugeBackColor;

	[SerializeField]
	private Color gaugeFillColor;

	[SerializeField]
	private float headerBottomSpacing;

	[Header("Header Tools (SM list)")]
	[SerializeField]
	private Color dividerColor;

	[SerializeField]
	private float dividerThickness;

	[SerializeField]
	private Vector2 resetButtonSize;

	[SerializeField]
	private int resetFontSize;

	[SerializeField]
	private Color resetButtonColor;

	[SerializeField]
	private Color resetTextColor;

	[Header("Footer Button (SM list)")]
	[SerializeField]
	private Vector2 footerButtonSize;

	[Tooltip("Distance from the bottom-right corner of the list box")]
	[SerializeField]
	private Vector2 footerMargin;

	[SerializeField]
	private int footerFontSize;

	[SerializeField]
	private Color footerButtonColor;

	[SerializeField]
	private Color footerTextColor;

	private LocalizedText partName;

	private Text levelLabel;

	private GameObject expGauge;

	private Image expFill;

	private string currentPart;

	private readonly List<GameObject> entrySpacers;

	private GameObject divider;

	private Button resetButton;

	private Action onReset;

	private Button footerButton;

	private LocalizedText footerLabel;

	private Action onFooter;

	public static ActionListPanel Instance
	{
		[CompilerGenerated]
		get
		{
			return _003CInstance_003Ek__BackingField;
		}
		[CompilerGenerated]
		private set
		{
			_003CInstance_003Ek__BackingField = value;
		}
	}

	public bool IsOpen
	{
		get
		{
			bool flag = (UnityEngine.Object)(object)content != (UnityEngine.Object)null;
			if (!flag)
			{
				return flag;
			}
			if (content != null)
			{
				return content.activeInHierarchy;
			}
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}
	}

	public RectTransform ContentRect
	{
		get
		{
			RectTransform val;
			if ((UnityEngine.Object)(object)content != (UnityEngine.Object)null)
			{
				if (content != null)
				{
					Transform transform = content.transform;
					if (transform == null)
					{
						goto IL_00ba;
					}
					bool flag = (object)((object)transform).GetType() != typeof(RectTransform);
					val = null;
					if (!flag)
					{
						val = (RectTransform)(object)transform;
					}
					if (val != null)
					{
						goto IL_0104;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				}
				return (RectTransform)(object)new NullReferenceException();
			}
			goto IL_00ba;
			IL_00ba:
			val = null;
			goto IL_0104;
			IL_0104:
			return val;
		}
	}

	public string CurrentPart => currentPart;

	private void Awake()
	{
		_003CInstance_003Ek__BackingField = this;
		BuildHeader();
		Hide();
	}

	private void OnDestroy()
	{
		if ((UnityEngine.Object)(object)_003CInstance_003Ek__BackingField == (UnityEngine.Object)(object)this)
		{
			_003CInstance_003Ek__BackingField = null;
		}
	}

	public unsafe void ShowPart(string partKey)
	{
		if (currentPart != partKey)
		{
			content.SetActive(true);
			ClearEntries();
			string currentPosePath = bodyPoseController.CurrentPosePath;
			List<MassageActionInfo> actions = MassageActionTable.GetActions(currentPosePath, partKey);
			if (actions._size == 0)
			{
				string[] array = new string[5];
				if (array.Length > 0)
				{
					array[0] = "[ActionListPanel] No actions for part '";
					if (array.Length > 1)
					{
						array[1] = partKey;
						if (array.Length > 2)
						{
							array[2] = "' in pose ";
							if (array.Length > 3)
							{
								array[3] = currentPosePath;
								if (array.Length > 4)
								{
									array[4] = ". Check the target's Part Key or MassageActions.csv.";
									string text = string.Concat(array);
									Debug.LogWarning((object)text);
									goto IL_01ae;
								}
							}
						}
					}
				}
				throw new IndexOutOfRangeException();
			}
			goto IL_01ae;
		}
		Hide();
		return;
		IL_01ae:
		bool flag = partKey == "self";
		int num;
		int num2;
		if (flag)
		{
			num = 0;
			num2 = 0;
		}
		else
		{
			MassageStateManager massageStateManager = MassageStateManager.Instance;
			int unlockedLevel = massageStateManager._003CState_003Ek__BackingField.GetUnlockedLevel(partKey);
			num = unlockedLevel;
			num2 = 0;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		Action action = (Action)num2;
		bool flag2 = flag;
		string text2 = partKey;
		List<object>.Enumerator enumerator = default;
		MassageActionInfo massageActionInfo = default;
		string newPart = default;
		int number = default;
		bool demoLocked3 = default;
		Color val = default;
		while (true)
		{
			if (enumerator.MoveNext())
			{
				bool flag8;
				if (!flag)
				{
					bool flag3 = massageActionInfo == null;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
					if (flag3)
					{
						throw new NullReferenceException();
					}
					object obj = massageActionInfo.number - num;
					int num3 = massageActionInfo.number ^ num;
					int num4 = massageActionInfo.number ^ obj;
					int num5 = num3 & num4;
					bool flag4 = num5 < 0;
					bool flag5 = (nint)obj < 0;
					bool flag6 = obj == null;
					bool flag7 = flag5 != flag4;
					flag8 = flag7 | flag6;
				}
				else
				{
					DataManager instance = DataManager.instance;
					if (DataManager.instance == null)
					{
						throw new NullReferenceException();
					}
					PlayerData nowPlayer = instance.nowPlayer;
					if (instance.nowPlayer == null)
					{
						throw new NullReferenceException();
					}
					if (massageActionInfo == null)
					{
						break;
					}
					bool flag9 = nowPlayer.m < massageActionInfo.unlockM;
					flag8 = !flag9;
				}
				bool flag10;
				if (!flag8)
				{
					flag10 = false;
				}
				else
				{
					if (massageActionInfo == null)
					{
						throw new NullReferenceException();
					}
					bool demoLocked = massageActionInfo.DemoLocked;
					flag10 = (byte)((demoLocked ? 1u : 0u) ^ 1u) != 0;
				}
				object obj2 = (flag2 ? 1 : 0) ^ 1;
				object obj3 = flag10 & obj2;
				bool flag11 = obj3 == null;
				object obj4 = !flag11;
				bool flag12;
				if (obj4 == null)
				{
					flag12 = false;
				}
				else
				{
					List<MassageActionInfo>.Enumerator enumerator3 = ((List<MassageActionInfo>)null).GetEnumerator();
					bool flag13 = enumerator3 == (List<MassageActionInfo>.Enumerator)(object)0;
					List<object>.Enumerator enumerator2 = (List<object>.Enumerator)0;
					if (flag13)
					{
						throw new NullReferenceException();
					}
					if (massageActionInfo == null)
					{
						throw new NullReferenceException();
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1057 @ rax_v75 (System.Collections.Generic.List`1<MassageActionInfo>+Enumerator<MassageActionInfo>)+20]");
					if ((nint)0 == 0)
					{
						throw new NullReferenceException();
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1057 @ rax_v75 (System.Collections.Generic.List`1<MassageActionInfo>+Enumerator<MassageActionInfo>)+20]");
					bool flag14 = ((MassageState)0).IsNewAction(text2, massageActionInfo.number);
					flag12 = flag14;
				}
				ActionEntryButton actionEntryButton = Object.Instantiate<ActionEntryButton>(entryPrefab, entryContainer);
				if (massageActionInfo != null)
				{
					if (flag12)
					{
						bool demoLocked2 = massageActionInfo.DemoLocked;
						if (actionEntryButton == null)
						{
							throw new NullReferenceException();
						}
					}
					actionEntryButton.Setup(massageActionInfo.key, flag10, massageActionInfo.level, newPart, number, demoLocked3);
					action = null;
					flag2 = flag;
					text2 = partKey;
					continue;
				}
				throw new NullReferenceException();
			}
			((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
			string newKey = "part_" + text2;
			partName.SetKey(newKey);
			Text component = ((Component)partName).GetComponent<Text>();
			((Graphic)component).color = val;
			bool active = (byte)((flag2 ? 1u : 0u) ^ 1u) != 0;
			GameObject gameObject = ((Component)levelLabel).gameObject;
			gameObject.SetActive(active);
			expGauge.SetActive(active);
			SetHeaderTools(null);
			if ((UnityEngine.Object)(object)footerButton != (UnityEngine.Object)null)
			{
				onFooter = action;
				GameObject gameObject2 = ((Component)footerButton).gameObject;
				gameObject2.SetActive(false);
			}
			if (!flag)
			{
				RefreshLevel(text2);
			}
			currentPart = text2;
			return;
		}
		throw new NullReferenceException();
	}

	public void ShowCustomEntries(string titleKey, List<CustomEntry> items, Color? titleColor = null, Action onReset = null)
	{
		if (content != null)
		{
			content.SetActive(true);
			ClearEntries();
			if (items != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18105E850");
				List<CustomEntry>.Enumerator enumerator = default;
				object obj = default;
				string text = default;
				Action onClick = default;
				string suffix = default;
				Action onPress = default;
				Action onRelease = default;
				while (enumerator.MoveNext())
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm1,8\"");
					if (obj != null)
					{
						AddEntrySpacer();
					}
					ActionEntryButton actionEntryButton = Object.Instantiate<ActionEntryButton>(entryPrefab, entryContainer);
					if (actionEntryButton != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						actionEntryButton.SetupCustom(text, onClick, (byte)(int)text != 0, suffix, onPress, onRelease);
						continue;
					}
					throw new NullReferenceException();
				}
				enumerator.Dispose();
				if (partName != null)
				{
					partName.SetKey(titleKey);
					if (titleColor != (object)0)
					{
					}
					if (partName != null)
					{
						Text component = ((Component)partName).GetComponent<Text>();
						if (component != null)
						{
							Color val = default;
							((Graphic)component).color = val;
							if (levelLabel != null)
							{
								GameObject gameObject = ((Component)levelLabel).gameObject;
								if (gameObject != null)
								{
									gameObject.SetActive(false);
									if (expGauge != null)
									{
										expGauge.SetActive(false);
										Action headerTools = default;
										SetHeaderTools(headerTools);
										if (!((UnityEngine.Object)(object)footerButton != (UnityEngine.Object)null))
										{
											goto IL_02b0;
										}
										onFooter = null;
										if (footerButton != null)
										{
											GameObject gameObject2 = ((Component)footerButton).gameObject;
											if (gameObject2 != null)
											{
												gameObject2.SetActive(false);
												goto IL_02b0;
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
		IL_02b0:
		currentPart = null;
	}

	public void SetFooterButton(string key, Action onClick, bool interactable = true)
	{
		if (key != null && (UnityEngine.Object)(object)footerButton == (UnityEngine.Object)null)
		{
			BuildFooterButton();
		}
		if ((UnityEngine.Object)(object)footerButton != (UnityEngine.Object)null)
		{
			onFooter = onClick;
			GameObject gameObject = ((Component)footerButton).gameObject;
			bool flag = key == null;
			bool active = !flag;
			gameObject.SetActive(active);
			if (key != null)
			{
				footerLabel.SetKey(key);
				((Selectable)footerButton).interactable = interactable;
			}
		}
	}

	public void SetFooterInteractable(bool interactable)
	{
		if ((UnityEngine.Object)(object)footerButton != (UnityEngine.Object)null)
		{
			((Selectable)footerButton).interactable = interactable;
		}
	}

	private unsafe void BuildFooterButton()
	{
		if (!((UnityEngine.Object)(object)content != (UnityEngine.Object)null))
		{
			return;
		}
		Type[] array = new Type[4];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		Type[] array2 = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v640 @ rdx_v72 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				array2 = null;
				runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
				if (flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type = default;
					throw type;
				}
			}
			array[0] = typeFromHandle;
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v831 @ rdx_v70 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				array2 = null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Button));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v978 @ rdx_v68 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				array2 = null;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type5 = default;
					throw type5;
				}
			}
			array[2] = typeFromHandle3;
			Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
			if ((object)typeFromHandle4 != null)
			{
				nint num4 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1066 @ rdx_v66 (Il2CppClass<System.Type[]>)+40]");
				object obj6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj7 = default;
				bool flag5 = obj7 == null;
				array2 = null;
				Type type6 = typeFromHandle4;
				if (flag5)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj8 = default;
					throw obj8;
				}
			}
			array[3] = typeFromHandle4;
			GameObject val = new GameObject("FooterButton", array);
			bool flag6 = val == null;
			int num5 = 0;
			text = "FooterButton";
			array2 = array;
			runtimeTypeHandle = (RuntimeTypeHandle)val;
			if (!flag6)
			{
				LayoutElement component = val.GetComponent<LayoutElement>();
				bool flag7 = component == null;
				num5 = 0;
				text = (string)0;
				array2 = array;
				runtimeTypeHandle = (RuntimeTypeHandle)val;
				if (!flag7)
				{
					nint num6 = (nint)component;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1098 @ r8_v11 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
					num5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1098 @ r8_v11 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
					array2 = (Type[])0;
					component.ignoreLayout = true;
					Transform transform = val.transform;
					bool flag8 = transform == null;
					Transform val2 = null;
					if (!flag8)
					{
						bool flag9 = (object)((object)transform).GetType() != typeof(RectTransform);
						val2 = null;
						if (!flag9)
						{
							val2 = transform;
						}
						bool flag10 = val2 == null;
						nint num7 = (nint)typeof(RectTransform);
						if (flag10)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							throw new IndexOutOfRangeException();
						}
					}
					bool flag11 = content == null;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)content;
					if (!flag11)
					{
						Transform transform2 = content.transform;
						bool flag12 = val2 == null;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)content;
						if (!flag12)
						{
							val2.SetParent(transform2, false);
							Vector2 val3 = default;
							((RectTransform)val2).anchorMax = val3;
							((RectTransform)val2).anchorMin = val3;
							((RectTransform)val2).pivot = val3;
							((RectTransform)val2).sizeDelta = val3;
							((RectTransform)val2).anchoredPosition = val3;
							Image component2 = val.GetComponent<Image>();
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ActionListPanel)+E0]");
							float radius = 0f * 0.5f;
							RoundedSprite.Apply(component2, radius);
							bool flag13 = component2 == null;
							Vector2 val4 = val3;
							num5 = 0;
							text = (string)0;
							array2 = null;
							runtimeTypeHandle = (RuntimeTypeHandle)component2;
							if (!flag13)
							{
								nint num8 = (nint)component2;
								val4 = (Vector2)footerButtonColor;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1187 @ r8_v20 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
								array2 = (Type[])0;
								object obj9 = default;
								((Graphic)component2).color = obj9;
								Button component3 = val.GetComponent<Button>();
								runtimeTypeHandle = (RuntimeTypeHandle)(this + 344);
								footerButton = component3;
								bool flag14 = footerButton == null;
								num5 = 0;
								text = (string)(object)component3;
								if (!flag14)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45760]");
									val4 = (Vector2)0;
									bool flag15 = footerButton == null;
									num5 = 0;
									text = (string)(object)component3;
									runtimeTypeHandle = (RuntimeTypeHandle)footerButton;
									if (!flag15)
									{
										ColorBlock val5 = default;
										((Selectable)footerButton).colors = val5;
										Button val6 = footerButton;
										bool flag16 = footerButton == null;
										num5 = 0;
										text = (string)(&val5);
										array2 = null;
										runtimeTypeHandle = (RuntimeTypeHandle)footerButton;
										if (!flag16)
										{
											UnityAction val7 = () =>
											{
												Action action = onFooter;
												if (onFooter != null)
												{
													IntPtr invoke_impl = ((Delegate)action).invoke_impl;
													IntPtr method = ((Delegate)action).method;
													IntPtr method_code = ((Delegate)action).method_code;
													Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v12 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
												}
											};
											bool flag17 = val6.m_OnClick == null;
											num5 = 0;
											text = (string)(object)this;
											array2 = (Type[])0;
											runtimeTypeHandle = (RuntimeTypeHandle)val7;
											if (!flag17)
											{
												((UnityEvent)val6.m_OnClick).AddListener(val7);
												ButtonHoverScale buttonHoverScale = val.AddComponent<ButtonHoverScale>();
												bool flag18 = buttonHoverScale == null;
												num5 = 0;
												text = (string)0;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)val;
												if (!flag18)
												{
													buttonHoverScale.selectable = (Selectable)(object)footerButton;
													ButtonLabelDim.AddTo(footerButton);
													val4 = (Vector2)footerTextColor;
													num5 = footerFontSize;
													Color color = default;
													Text val8 = CreateLabel("Label", val2, footerFontSize, color);
													bool flag19 = val8 == null;
													text = "Label";
													array2 = (Type[])(object)val2;
													runtimeTypeHandle = (RuntimeTypeHandle)this;
													if (!flag19)
													{
														val8.alignment = (TextAnchor)4;
														val8.fontStyle = (FontStyle)1;
														RectTransform rectTransform = ((Graphic)val8).rectTransform;
														nint num9 = (nint)typeof(Vector2);
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v468 @ rcx_v61 (Il2CppClass<UnityEngine.Vector2>)+B8]");
														nint num10 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v423 @ rdx_v53 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
														radius = 0f;
														bool flag20 = rectTransform == null;
														text = (string)num10;
														array2 = null;
														runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
														if (!flag20)
														{
															rectTransform.anchorMin = val3;
															RectTransform rectTransform2 = ((Graphic)val8).rectTransform;
															nint num11 = (nint)typeof(Vector2);
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v469 @ rcx_v65 (Il2CppClass<UnityEngine.Vector2>)+B8]");
															nint num12 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v424 @ rdx_v56 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
															radius = 0f;
															bool flag21 = rectTransform2 == null;
															val4 = val3;
															text = (string)num12;
															array2 = null;
															runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
															if (!flag21)
															{
																rectTransform2.anchorMax = val3;
																RectTransform rectTransform3 = ((Graphic)val8).rectTransform;
																RectTransform rectTransform4 = ((Graphic)val8).rectTransform;
																nint num13 = (nint)typeof(Vector2);
																bool flag22 = rectTransform4 == null;
																val4 = val3;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v470 @ rcx_v70 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																text = (string)0;
																array2 = null;
																runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
																if (!flag22)
																{
																	rectTransform4.offsetMax = val3;
																	bool flag23 = rectTransform3 == null;
																	val4 = val3;
																	text = (string)val3;
																	array2 = null;
																	runtimeTypeHandle = (RuntimeTypeHandle)rectTransform4;
																	if (!flag23)
																	{
																		rectTransform3.offsetMin = val3;
																		GameObject gameObject = ((Component)val8).gameObject;
																		bool flag24 = gameObject == null;
																		val4 = val3;
																		text = null;
																		array2 = null;
																		runtimeTypeHandle = (RuntimeTypeHandle)val8;
																		if (!flag24)
																		{
																			LocalizedText localizedText = gameObject.AddComponent<LocalizedText>();
																			footerLabel = localizedText;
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
					}
				}
			}
		}
		throw new NullReferenceException();
	}

	public void SetResetInteractable(bool interactable)
	{
		if ((UnityEngine.Object)(object)resetButton != (UnityEngine.Object)null)
		{
			((Selectable)resetButton).interactable = interactable;
		}
	}

	private void SetHeaderTools(Action reset)
	{
		onReset = reset;
		bool flag = reset == null;
		bool active = !flag;
		if ((UnityEngine.Object)(object)divider != (UnityEngine.Object)null)
		{
			divider.SetActive(active);
		}
		if ((UnityEngine.Object)(object)resetButton != (UnityEngine.Object)null)
		{
			GameObject gameObject = ((Component)resetButton).gameObject;
			gameObject.SetActive(active);
			((Selectable)resetButton).interactable = false;
		}
	}

	private void SetTitleColor(Color color)
	{
		Text component = ((Component)partName).GetComponent<Text>();
		object obj = default;
		((Graphic)component).color = obj;
	}

	private void SetLevelVisible(bool visible)
	{
		GameObject gameObject = ((Component)levelLabel).gameObject;
		gameObject.SetActive(visible);
		expGauge.SetActive(visible);
	}

	public void Hide()
	{
		ClearEntries();
		currentPart = null;
		if ((UnityEngine.Object)(object)content != (UnityEngine.Object)null)
		{
			content.SetActive(false);
		}
	}

	private void RefreshLevel(string partKey)
	{
		int level = MassageProgress.GetLevel(partKey);
		string format;
		if (MassageProgress.IsMaxLevel(partKey))
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			format = "Lv.{0} MAX";
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			format = "Lv.{0}";
		}
		object arg = default;
		string text = string.Format(format, arg);
		levelLabel.text = text;
		Font currentFont = LanguageManager.GetCurrentFont();
		if ((UnityEngine.Object)(object)currentFont != (UnityEngine.Object)null)
		{
			levelLabel.font = currentFont;
		}
		int expToNext = MassageProgress.GetExpToNext(partKey);
		float num2;
		if (expToNext > 0)
		{
			int exp = MassageProgress.GetExp(partKey);
			int num = exp / expToNext;
			num2 = num;
		}
		else
		{
			num2 = 1f;
		}
		RectTransform rectTransform = ((Graphic)expFill).rectTransform;
		Vector2 anchorMax = default;
		rectTransform.anchorMax = anchorMax;
		bool flag = num2 < 0f;
		bool flag2 = num2 == 0f;
		bool flag3 = !flag;
		bool flag4 = !flag2;
		bool enabled = flag4 & flag3;
		((Behaviour)expFill).enabled = enabled;
	}

	private unsafe void ClearEntries()
	{
		Component val = (Component)(object)entryContainer;
		if (entryContainer != null)
		{
			ActionEntryButton[] componentsInChildren = ((Component)entryContainer).GetComponentsInChildren<ActionEntryButton>(true);
			bool flag = componentsInChildren == null;
			object obj = 0;
			object obj2 = 0;
			Component val2 = (Component)(object)entryContainer;
			if (!flag)
			{
				List<object>.Enumerator enumerator = default;
				GameObject val3 = default;
				while (true)
				{
					if ((nint)obj2 < componentsInChildren.Length)
					{
						bool flag2 = (nint)obj >= componentsInChildren.Length;
						val = val2;
						if (!flag2)
						{
							bool flag3 = componentsInChildren[obj] == null;
							val = val2;
							if (flag3)
							{
								break;
							}
							GameObject gameObject = ((Component)componentsInChildren[obj]).gameObject;
							bool flag4 = gameObject == null;
							val = (Component)(object)componentsInChildren[obj];
							if (flag4)
							{
								break;
							}
							gameObject.SetActive(false);
							GameObject gameObject2 = ((Component)componentsInChildren[obj]).gameObject;
							Object.Destroy((UnityEngine.Object)(object)gameObject2);
							obj++;
							obj2 = obj;
							val2 = (Component)(object)gameObject2;
							continue;
						}
						throw new IndexOutOfRangeException();
					}
					bool flag5 = entrySpacers == null;
					val = val2;
					if (flag5)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					while (enumerator.MoveNext())
					{
						bool flag6 = val3 == null;
						List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
						if (!flag6)
						{
							val3.SetActive(false);
							Object.Destroy((UnityEngine.Object)(object)val3);
							continue;
						}
						throw new NullReferenceException();
					}
					((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
					val = (Component)(object)entrySpacers;
					if (entrySpacers == null)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ rcx_v4 (UnityEngine.Component)+1C]");
					_ = (nint)0 + (nint)1;
					_ = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ rcx_v4 (UnityEngine.Component)+18]");
					if ((nint)0 > (nint)0)
					{
						IntPtr cachedPtr = ((UnityEngine.Object)val).m_CachedPtr;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ rcx_v4 (UnityEngine.Component)+18]");
						Array.Clear((Array)(nint)cachedPtr, 0, 0);
					}
					return;
				}
			}
		}
		throw new NullReferenceException();
	}

	private void AddEntrySpacer()
	{
		Component val = (Component)(object)entryPrefab;
		bool flag = entryPrefab == null;
		IntPtr intPtr = default;
		nint num = intPtr;
		IndexOutOfRangeException ex;
		if (!flag)
		{
			Transform transform = ((Component)entryPrefab).transform;
			bool flag2 = transform == null;
			num = (nint)typeof(RectTransform);
			if (!flag2)
			{
				bool flag3 = (object)((object)transform).GetType() != typeof(RectTransform);
				Transform val2 = null;
				if (!flag3)
				{
					val2 = transform;
				}
				bool flag4 = val2 == null;
				nint num2 = unchecked((nint)null);
				nint num3 = (nint)typeof(RectTransform);
				ex = (IndexOutOfRangeException)(object)transform;
				if (flag4)
				{
					goto IL_0689;
				}
				bool flag5 = (object)((object)transform).GetType() != typeof(RectTransform);
				num2 = unchecked((nint)null);
				if (!flag5)
				{
					num2 = (nint)transform;
				}
				Rect rect = ((RectTransform)num2).rect;
				Type[] array = new Type[2];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag6 = array == null;
				Type[] array2 = null;
				num = unchecked((nint)null);
				val = (Component)(object)typeof(RectTransform);
				if (!flag6)
				{
					bool flag7 = (object)typeFromHandle == null;
					num3 = unchecked((nint)null);
					if (!flag7)
					{
						nint num4 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v510 @ rdx_v32 (Il2CppClass<System.Type[]>)+40]");
						num3 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj = default;
						bool flag8 = obj == null;
						array2 = null;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v510 @ rdx_v32 (Il2CppClass<System.Type[]>)+40]");
						num = 0;
						val = (Component)(object)typeFromHandle;
						if (flag8)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type = default;
							throw type;
						}
					}
					bool flag9 = array.Length <= 0;
					array2 = null;
					if (!flag9)
					{
						array[0] = typeFromHandle;
						Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
						bool flag10 = (object)typeFromHandle2 == null;
						num3 = unchecked((nint)null);
						if (!flag10)
						{
							nint num5 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rdx_v30 (Il2CppClass<System.Type[]>)+40]");
							num3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj2 = default;
							bool flag11 = obj2 == null;
							array2 = null;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v538 @ rdx_v30 (Il2CppClass<System.Type[]>)+40]");
							nint num6 = 0;
							Type type2 = typeFromHandle2;
							if (flag11)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								object obj3 = default;
								throw obj3;
							}
						}
						bool flag12 = array.Length <= 1;
						array2 = null;
						if (!flag12)
						{
							array[1] = typeFromHandle2;
							GameObject val3 = new GameObject("EntrySpacer", array);
							bool flag13 = val3 == null;
							array2 = array;
							num2 = unchecked((nint)null);
							num = unchecked((nint)"EntrySpacer");
							val = (Component)(object)val3;
							if (!flag13)
							{
								Transform transform2 = val3.transform;
								bool flag14 = transform2 == null;
								array2 = array;
								num2 = unchecked((nint)null);
								num = unchecked((nint)null);
								val = (Component)(object)val3;
								if (!flag14)
								{
									transform2.SetParent(entryContainer, false);
									RectTransform component = val3.GetComponent<RectTransform>();
									bool flag15 = component == null;
									array2 = null;
									num2 = unchecked((nint)null);
									num = 0;
									val = (Component)(object)val3;
									if (!flag15)
									{
										Vector2 val4 = default;
										component.sizeDelta = val4;
										LayoutElement component2 = val3.GetComponent<LayoutElement>();
										bool flag16 = component2 == null;
										Vector2 val5 = val4;
										array2 = null;
										num2 = unchecked((nint)null);
										num = 0;
										val = (Component)(object)val3;
										if (!flag16)
										{
											nint num7 = (nint)component2;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v566 @ r8_v10 (Il2CppClass<UnityEngine.UI.LayoutElement>)+398]");
											num = 0;
											component2.preferredHeight = (float)val4;
											component2.minHeight = (float)val4;
											nint num8 = (nint)component2;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v577 @ r8_v14 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3E0]");
											array2 = (Type[])0;
											component2.flexibleHeight = 0f;
											List<object> list = (List<object>)(object)entrySpacers;
											bool flag17 = entrySpacers == null;
											float num9 = 0f;
											val5 = val4;
											num2 = unchecked((nint)null);
											val = (Component)(object)entrySpacers;
											if (!flag17)
											{
												int version = list._version + 1;
												list._version = version;
												num = (nint)list._items;
												array2 = (Type[])list._size;
												bool flag18 = list._items == null;
												num9 = 0f;
												val5 = val4;
												num2 = 0;
												val = (Component)(object)entrySpacers;
												if (!flag18)
												{
													int size = list._size;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v236 @ rdx_v5 (Il2CppClass<UnityEngine.RectTransform>)+18]");
													if ((nint)size >= (nint)0)
													{
														((List<object>)(object)entrySpacers).AddWithResize((object)val3);
														return;
													}
													int size2 = list._size + 1;
													list._size = size2;
													int size3 = list._size;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v236 @ rdx_v5 (Il2CppClass<UnityEngine.RectTransform>)+18]");
													bool flag19 = (nint)size3 >= (nint)0;
													num9 = 0f;
													val5 = val4;
													num2 = 0;
													num3 = (nint)list._items;
													if (!flag19)
													{
														return;
													}
													goto IL_0660;
												}
											}
										}
									}
								}
							}
							goto IL_05a9;
						}
					}
					goto IL_0660;
				}
			}
		}
		goto IL_05a9;
		IL_0689:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		return;
		IL_05a9:
		throw new NullReferenceException();
		IL_0660:
		ex = new IndexOutOfRangeException();
		goto IL_0689;
	}

	private unsafe void BuildHeader()
	{
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v647 @ rdx_v153 (Il2CppClass<System.Type[]>)+40]");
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
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(HorizontalLayoutGroup));
			if ((object)typeFromHandle2 != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v991 @ rdx_v151 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
			if ((object)typeFromHandle3 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1120 @ rdx_v149 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type5 = default;
					throw type5;
				}
			}
			array[2] = typeFromHandle3;
			GameObject val = new GameObject("PartHeader", array);
			bool flag5 = val == null;
			Type[] array2 = array;
			int num4 = 0;
			text = "PartHeader";
			runtimeTypeHandle = (RuntimeTypeHandle)val;
			if (!flag5)
			{
				Transform transform = val.transform;
				bool flag6 = transform == null;
				array2 = array;
				num4 = 0;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)val;
				if (!flag6)
				{
					transform.SetParent(entryContainer, false);
					Transform transform2 = val.transform;
					bool flag7 = transform2 == null;
					array2 = null;
					num4 = 0;
					text = null;
					runtimeTypeHandle = (RuntimeTypeHandle)val;
					if (!flag7)
					{
						transform2.SetAsFirstSibling();
						HorizontalLayoutGroup component = val.GetComponent<HorizontalLayoutGroup>();
						bool flag8 = component == null;
						array2 = null;
						num4 = 0;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)val;
						if (!flag8)
						{
							((LayoutGroup)component).childAlignment = (TextAnchor)3;
							float num5 = headerSpacing;
							((HorizontalOrVerticalLayoutGroup)component).spacing = headerSpacing;
							((HorizontalOrVerticalLayoutGroup)component).childControlWidth = true;
							((HorizontalOrVerticalLayoutGroup)component).childControlHeight = true;
							((HorizontalOrVerticalLayoutGroup)component).childForceExpandWidth = false;
							((HorizontalOrVerticalLayoutGroup)component).childForceExpandHeight = false;
							float num6 = (float)headerFontSize * 1.6f;
							RectTransform component2 = val.GetComponent<RectTransform>();
							bool flag9 = component2 == null;
							array2 = null;
							num4 = 0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)val;
							if (!flag9)
							{
								Vector2 val2 = default;
								component2.sizeDelta = val2;
								LayoutElement component3 = val.GetComponent<LayoutElement>();
								bool flag10 = component3 == null;
								Vector2 val3 = val2;
								array2 = null;
								num4 = 0;
								text = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)val;
								if (!flag10)
								{
									component3.preferredWidth = headerWidth;
									component3.preferredHeight = num6;
									Transform transform3 = val.transform;
									val3 = (Vector2)partNameColor;
									num4 = headerFontSize;
									Color color = default;
									Text val4 = CreateLabel("PartName", transform3, headerFontSize, color);
									bool flag11 = val4 == null;
									num5 = num6;
									array2 = (Type[])(object)transform3;
									text = "PartName";
									runtimeTypeHandle = (RuntimeTypeHandle)this;
									if (!flag11)
									{
										GameObject gameObject = ((Component)val4).gameObject;
										bool flag12 = gameObject == null;
										num5 = num6;
										array2 = (Type[])(object)transform3;
										text = null;
										runtimeTypeHandle = (RuntimeTypeHandle)val4;
										if (!flag12)
										{
											LocalizedText localizedText = gameObject.AddComponent<LocalizedText>();
											partName = localizedText;
											Transform transform4 = val.transform;
											val3 = (Vector2)levelColor;
											num4 = levelFontSize;
											Text val5 = CreateLabel("Level", transform4, levelFontSize, color);
											levelLabel = val5;
											Type[] array3 = new Type[3];
											Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
											bool flag13 = array3 == null;
											num5 = num6;
											array2 = (Type[])(object)transform4;
											text = null;
											runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
											if (!flag13)
											{
												if ((object)typeFromHandle4 != null)
												{
													nint num7 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1573 @ rdx_v147 (Il2CppClass<System.Type[]>)+40]");
													object obj6 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj7 = default;
													bool flag14 = obj7 == null;
													num5 = num6;
													array2 = (Type[])(object)transform4;
													Type type6 = typeFromHandle4;
													if (flag14)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type7 = default;
														throw type7;
													}
												}
												array3[0] = typeFromHandle4;
												Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
												if ((object)typeFromHandle5 != null)
												{
													nint num8 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1601 @ rdx_v145 (Il2CppClass<System.Type[]>)+40]");
													object obj8 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj9 = default;
													bool flag15 = obj9 == null;
													num5 = num6;
													array2 = (Type[])(object)transform4;
													Type type8 = typeFromHandle5;
													if (flag15)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type9 = default;
														throw type9;
													}
												}
												array3[1] = typeFromHandle5;
												Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
												if ((object)typeFromHandle6 != null)
												{
													nint num9 = (nint)array3;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1629 @ rdx_v143 (Il2CppClass<System.Type[]>)+40]");
													object obj10 = 0;
													Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
													object obj11 = default;
													bool flag16 = obj11 == null;
													num5 = num6;
													array2 = (Type[])(object)transform4;
													Type type10 = typeFromHandle6;
													if (flag16)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
														Type type11 = default;
														throw type11;
													}
												}
												array3[2] = typeFromHandle6;
												GameObject val6 = new GameObject("ExpGauge", array3);
												bool flag17 = val6 == null;
												num5 = num6;
												array2 = array3;
												num4 = 0;
												text = "ExpGauge";
												runtimeTypeHandle = (RuntimeTypeHandle)val6;
												if (!flag17)
												{
													Transform transform5 = val6.transform;
													Transform transform6 = val.transform;
													bool flag18 = transform5 == null;
													num5 = num6;
													array2 = array3;
													num4 = 0;
													text = null;
													runtimeTypeHandle = (RuntimeTypeHandle)val;
													if (!flag18)
													{
														transform5.SetParent(transform6, false);
														expGauge = val6;
														Image component4 = val6.GetComponent<Image>();
														bool flag19 = component4 == null;
														num5 = num6;
														array2 = null;
														num4 = 0;
														text = (string)0;
														runtimeTypeHandle = (RuntimeTypeHandle)val6;
														if (!flag19)
														{
															nint num10 = (nint)component4;
															val3 = (Vector2)gaugeBackColor;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1653 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
															num4 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1653 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
															array2 = (Type[])0;
															Vector2 val7 = default;
															((Graphic)component4).color = val7;
															Image component5 = val6.GetComponent<Image>();
															bool flag20 = component5 == null;
															num5 = num6;
															text = (string)0;
															runtimeTypeHandle = (RuntimeTypeHandle)val6;
															if (!flag20)
															{
																nint num11 = (nint)component5;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1657 @ r8_v33 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
																num4 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1657 @ r8_v33 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
																array2 = (Type[])0;
																((Graphic)component5).raycastTarget = false;
																LayoutElement component6 = val6.GetComponent<LayoutElement>();
																bool flag21 = component6 == null;
																num5 = num6;
																text = (string)0;
																runtimeTypeHandle = (RuntimeTypeHandle)val6;
																if (!flag21)
																{
																	component6.preferredWidth = (float)gaugeSize;
																	nint num12 = (nint)component6;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ActionListPanel)+74]");
																	num5 = 0f;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1667 @ r8_v37 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
																	array2 = (Type[])0;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ActionListPanel)+74]");
																	component6.preferredHeight = 0f;
																	Type[] array4 = new Type[1];
																	Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																	bool flag22 = array4 == null;
																	text = null;
																	runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
																	if (!flag22)
																	{
																		if ((object)typeFromHandle7 != null)
																		{
																			nint num13 = (nint)array4;
																			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1684 @ rdx_v141 (Il2CppClass<System.Type[]>)+40]");
																			object obj12 = 0;
																			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																			object obj13 = default;
																			bool flag23 = obj13 == null;
																			Type type12 = typeFromHandle7;
																			if (flag23)
																			{
																				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																				Type type13 = default;
																				throw type13;
																			}
																		}
																		array4[0] = typeFromHandle7;
																		GameObject val8 = new GameObject("FillArea", array4);
																		bool flag24 = val8 == null;
																		array2 = array4;
																		num4 = 0;
																		text = "FillArea";
																		runtimeTypeHandle = (RuntimeTypeHandle)val8;
																		if (!flag24)
																		{
																			Transform transform7 = val8.transform;
																			Transform transform8 = val6.transform;
																			bool flag25 = transform7 == null;
																			array2 = array4;
																			num4 = 0;
																			text = null;
																			runtimeTypeHandle = (RuntimeTypeHandle)val6;
																			if (!flag25)
																			{
																				transform7.SetParent(transform8, false);
																				RectTransform component7 = val8.GetComponent<RectTransform>();
																				nint num14 = (nint)typeof(Vector2);
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v312 @ rcx_v99 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																				nint num15 = 0;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v225 @ rdx_v88 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																				num5 = 0f;
																				bool flag26 = component7 == null;
																				array2 = null;
																				num4 = 0;
																				text = (string)num15;
																				runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
																				if (!flag26)
																				{
																					component7.anchorMin = val2;
																					component7.anchorMax = val2;
																					component7.offsetMin = val2;
																					component7.offsetMax = val2;
																					Type[] array5 = new Type[2];
																					Type typeFromHandle8 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																					bool flag27 = array5 == null;
																					val3 = val2;
																					num5 = -2f;
																					array2 = null;
																					num4 = 0;
																					text = null;
																					runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
																					if (!flag27)
																					{
																						if ((object)typeFromHandle8 != null)
																						{
																							nint num16 = (nint)array5;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1786 @ rdx_v139 (Il2CppClass<System.Type[]>)+40]");
																							object obj14 = 0;
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																							object obj15 = default;
																							bool flag28 = obj15 == null;
																							val3 = val2;
																							num5 = -2f;
																							array2 = null;
																							num4 = 0;
																							Type type14 = typeFromHandle8;
																							if (flag28)
																							{
																								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																								Type type15 = default;
																								throw type15;
																							}
																						}
																						array5[0] = typeFromHandle8;
																						Type typeFromHandle9 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
																						if ((object)typeFromHandle9 != null)
																						{
																							nint num17 = (nint)array5;
																							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1814 @ rdx_v137 (Il2CppClass<System.Type[]>)+40]");
																							object obj16 = 0;
																							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																							object obj17 = default;
																							bool flag29 = obj17 == null;
																							val3 = val2;
																							num5 = -2f;
																							array2 = null;
																							num4 = 0;
																							Type type16 = typeFromHandle9;
																							if (flag29)
																							{
																								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																								Type type17 = default;
																								throw type17;
																							}
																						}
																						array5[1] = typeFromHandle9;
																						GameObject val9 = new GameObject("Fill", array5);
																						bool flag30 = val9 == null;
																						val3 = val2;
																						num5 = -2f;
																						array2 = array5;
																						num4 = 0;
																						text = "Fill";
																						runtimeTypeHandle = (RuntimeTypeHandle)val9;
																						if (!flag30)
																						{
																							Transform transform9 = val9.transform;
																							Transform transform10 = val8.transform;
																							bool flag31 = transform9 == null;
																							val3 = val2;
																							num5 = -2f;
																							array2 = array5;
																							num4 = 0;
																							text = null;
																							runtimeTypeHandle = (RuntimeTypeHandle)val8;
																							if (!flag31)
																							{
																								transform9.SetParent(transform10, false);
																								Image val10 = (expFill = val9.GetComponent<Image>());
																								runtimeTypeHandle = (RuntimeTypeHandle)expFill;
																								bool flag32 = expFill == null;
																								val3 = val2;
																								num5 = -2f;
																								array2 = null;
																								num4 = 0;
																								text = (string)(object)val10;
																								if (!flag32)
																								{
																									IntPtr value = runtimeTypeHandle.value;
																									val3 = (Vector2)gaugeFillColor;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1840 @ r8_v47 (System.IntPtr)+2B0]");
																									array2 = (Type[])0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1840 @ r8_v47 (System.IntPtr)+2A8] (should have been resolved before IL gen)");
																									runtimeTypeHandle = (RuntimeTypeHandle)expFill;
																									bool flag33 = expFill == null;
																									num5 = -2f;
																									num4 = 0;
																									text = (string)(&val7);
																									if (!flag33)
																									{
																										IntPtr value2 = runtimeTypeHandle.value;
																										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1842 @ r8_v49 (System.IntPtr)+2D0]");
																										array2 = (Type[])0;
																										Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1842 @ r8_v49 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
																										bool flag34 = expFill == null;
																										num5 = -2f;
																										num4 = 0;
																										text = null;
																										runtimeTypeHandle = (RuntimeTypeHandle)expFill;
																										if (!flag34)
																										{
																											RectTransform rectTransform = ((Graphic)expFill).rectTransform;
																											nint num18 = (nint)typeof(Vector2);
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v313 @ rcx_v124 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																											nint num19 = 0;
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v226 @ rdx_v109 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																											num5 = 0f;
																											bool flag35 = rectTransform == null;
																											num4 = 0;
																											text = (string)num19;
																											runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
																											if (!flag35)
																											{
																												rectTransform.anchorMin = val2;
																												rectTransform.anchorMax = val2;
																												rectTransform.offsetMin = val2;
																												nint num20 = (nint)typeof(Vector2);
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1939 @ rax_v146 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																												nint num21 = 0;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1940 @ rcx_v132 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																												num5 = 0f;
																												rectTransform.offsetMax = val2;
																												Transform transform11 = val.transform;
																												BuildHeaderTools(transform11, num6);
																												Type[] array6 = new Type[2];
																												Type typeFromHandle10 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																												bool flag36 = array6 == null;
																												float num22 = num6;
																												val3 = val2;
																												array2 = null;
																												num4 = 0;
																												text = null;
																												runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
																												if (!flag36)
																												{
																													if ((object)typeFromHandle10 != null)
																													{
																														nint num23 = (nint)array6;
																														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1962 @ rdx_v135 (Il2CppClass<System.Type[]>)+40]");
																														object obj18 = 0;
																														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																														object obj19 = default;
																														bool flag37 = obj19 == null;
																														num22 = num6;
																														val3 = val2;
																														array2 = null;
																														num4 = 0;
																														Type type18 = typeFromHandle10;
																														if (flag37)
																														{
																															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																															Type type19 = default;
																															throw type19;
																														}
																													}
																													array6[0] = typeFromHandle10;
																													Type typeFromHandle11 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
																													if ((object)typeFromHandle11 != null)
																													{
																														nint num24 = (nint)array6;
																														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1990 @ rdx_v133 (Il2CppClass<System.Type[]>)+40]");
																														object obj20 = 0;
																														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
																														object obj21 = default;
																														bool flag38 = obj21 == null;
																														num22 = num6;
																														val3 = val2;
																														array2 = null;
																														num4 = 0;
																														Type type20 = typeFromHandle11;
																														if (flag38)
																														{
																															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																															object obj22 = default;
																															throw obj22;
																														}
																													}
																													array6[1] = typeFromHandle11;
																													GameObject val11 = new GameObject("HeaderSpacer", array6);
																													bool flag39 = val11 == null;
																													num22 = num6;
																													val3 = val2;
																													array2 = array6;
																													num4 = 0;
																													text = "HeaderSpacer";
																													runtimeTypeHandle = (RuntimeTypeHandle)val11;
																													if (!flag39)
																													{
																														Transform transform12 = val11.transform;
																														bool flag40 = transform12 == null;
																														num22 = num6;
																														val3 = val2;
																														array2 = array6;
																														num4 = 0;
																														text = null;
																														runtimeTypeHandle = (RuntimeTypeHandle)val11;
																														if (!flag40)
																														{
																															transform12.SetParent(entryContainer, false);
																															Transform transform13 = val11.transform;
																															bool flag41 = transform13 == null;
																															num22 = num6;
																															val3 = val2;
																															array2 = null;
																															num4 = 0;
																															text = null;
																															runtimeTypeHandle = (RuntimeTypeHandle)val11;
																															if (!flag41)
																															{
																																transform13.SetSiblingIndex(1);
																																RectTransform component8 = val11.GetComponent<RectTransform>();
																																num5 = headerBottomSpacing;
																																bool flag42 = component8 == null;
																																num22 = num6;
																																val3 = val2;
																																array2 = null;
																																num4 = 0;
																																text = (string)0;
																																runtimeTypeHandle = (RuntimeTypeHandle)val11;
																																if (!flag42)
																																{
																																	component8.sizeDelta = val2;
																																	LayoutElement component9 = val11.GetComponent<LayoutElement>();
																																	bool flag43 = component9 == null;
																																	num22 = num6;
																																	val3 = val2;
																																	array2 = null;
																																	num4 = 0;
																																	text = (string)0;
																																	runtimeTypeHandle = (RuntimeTypeHandle)val11;
																																	if (!flag43)
																																	{
																																		nint num25 = (nint)component9;
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2014 @ r8_v59 (Il2CppClass<UnityEngine.UI.LayoutElement>)+398]");
																																		object obj23 = 0;
																																		component9.preferredHeight = headerBottomSpacing;
																																		component9.minHeight = headerBottomSpacing;
																																		nint num26 = (nint)component9;
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2025 @ r8_v63 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3D8]");
																																		object obj24 = 0;
																																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v2025 @ r8_v63 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3E0]");
																																		object obj25 = 0;
																																		Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v973 @ rax_v169 (should have been resolved before IL gen)");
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

	private unsafe void BuildHeaderTools(Transform row, float headerHeight)
	{
		Type[] array = new Type[3];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		nint num = unchecked((nint)null);
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v499 @ rdx_v103 (Il2CppClass<System.Type[]>)+40]");
				num = 0;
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
			Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
			if ((object)typeFromHandle2 != null)
			{
				nint num3 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v836 @ rdx_v101 (Il2CppClass<System.Type[]>)+40]");
				object obj2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj3 = default;
				bool flag3 = obj3 == null;
				Type type2 = typeFromHandle2;
				if (flag3)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type3 = default;
					throw type3;
				}
			}
			array[1] = typeFromHandle2;
			Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
			if ((object)typeFromHandle3 != null)
			{
				nint num4 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v983 @ rdx_v99 (Il2CppClass<System.Type[]>)+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				bool flag4 = obj5 == null;
				Type type4 = typeFromHandle3;
				if (flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Type type5 = default;
					throw type5;
				}
			}
			array[2] = typeFromHandle3;
			GameObject val = (divider = new GameObject("Divider", array));
			bool flag5 = divider == null;
			Type[] array2 = array;
			nint num5 = unchecked((nint)null);
			num = (nint)val;
			runtimeTypeHandle = (RuntimeTypeHandle)divider;
			if (!flag5)
			{
				LayoutElement component = divider.GetComponent<LayoutElement>();
				bool flag6 = component == null;
				array2 = array;
				num5 = unchecked((nint)null);
				num = 0;
				runtimeTypeHandle = (RuntimeTypeHandle)divider;
				if (!flag6)
				{
					nint num6 = (nint)component;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1130 @ r8_v13 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
					num5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1130 @ r8_v13 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
					array2 = (Type[])0;
					component.ignoreLayout = true;
					bool flag7 = divider == null;
					num = 1;
					runtimeTypeHandle = (RuntimeTypeHandle)divider;
					if (!flag7)
					{
						Transform transform = divider.transform;
						bool flag8 = transform == null;
						num = (nint)typeof(RectTransform);
						runtimeTypeHandle = (RuntimeTypeHandle)divider;
						if (!flag8)
						{
							bool flag9 = (object)((object)transform).GetType() != typeof(RectTransform);
							Transform val2 = null;
							if (!flag9)
							{
								val2 = transform;
							}
							bool flag10 = val2 == null;
							nint num7 = (nint)typeof(RectTransform);
							if (flag10)
							{
								goto IL_0f2f;
							}
							val2.SetParent(row, false);
							Vector2 val3 = default;
							((RectTransform)val2).anchorMin = val3;
							((RectTransform)val2).anchorMax = val3;
							((RectTransform)val2).pivot = val3;
							((RectTransform)val2).sizeDelta = val3;
							float num8 = headerBottomSpacing;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
							object obj6 = num8 ^ 0;
							float num9 = dividerThickness * 0.5f;
							float num10 = (float)obj6 * 0.5f;
							float num11 = num10 + num9;
							((RectTransform)val2).anchoredPosition = val3;
							bool flag11 = divider == null;
							Vector2 val4 = val3;
							array2 = null;
							num5 = unchecked((nint)null);
							num = (nint)val3;
							runtimeTypeHandle = (RuntimeTypeHandle)divider;
							if (!flag11)
							{
								Image component2 = divider.GetComponent<Image>();
								bool flag12 = component2 == null;
								val4 = val3;
								array2 = null;
								num5 = unchecked((nint)null);
								num = 0;
								runtimeTypeHandle = (RuntimeTypeHandle)divider;
								if (!flag12)
								{
									nint num12 = (nint)component2;
									val4 = (Vector2)dividerColor;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1380 @ r8_v21 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
									num5 = 0;
									Vector2 val5 = default;
									((Graphic)component2).color = val5;
									nint num13 = (nint)component2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1385 @ r8_v23 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
									array2 = (Type[])0;
									((Graphic)component2).raycastTarget = false;
									Type[] array3 = new Type[4];
									Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
									bool flag13 = array3 == null;
									num = unchecked((nint)null);
									runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
									if (!flag13)
									{
										if ((object)typeFromHandle4 != null)
										{
											nint num14 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1403 @ rdx_v97 (Il2CppClass<System.Type[]>)+40]");
											object obj7 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj8 = default;
											bool flag14 = obj8 == null;
											Type type6 = typeFromHandle4;
											if (flag14)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												Type type7 = default;
												throw type7;
											}
										}
										array3[0] = typeFromHandle4;
										Type typeFromHandle5 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
										if ((object)typeFromHandle5 != null)
										{
											nint num15 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1431 @ rdx_v95 (Il2CppClass<System.Type[]>)+40]");
											object obj9 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj10 = default;
											bool flag15 = obj10 == null;
											Type type8 = typeFromHandle5;
											if (flag15)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												Type type9 = default;
												throw type9;
											}
										}
										array3[1] = typeFromHandle5;
										Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Button));
										if ((object)typeFromHandle6 != null)
										{
											nint num16 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1459 @ rdx_v93 (Il2CppClass<System.Type[]>)+40]");
											object obj11 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj12 = default;
											bool flag16 = obj12 == null;
											Type type10 = typeFromHandle6;
											if (flag16)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												Type type11 = default;
												throw type11;
											}
										}
										array3[2] = typeFromHandle6;
										Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(LayoutElement));
										if ((object)typeFromHandle7 != null)
										{
											nint num17 = (nint)array3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1487 @ rdx_v91 (Il2CppClass<System.Type[]>)+40]");
											object obj13 = 0;
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
											object obj14 = default;
											bool flag17 = obj14 == null;
											Type type12 = typeFromHandle7;
											if (flag17)
											{
												Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
												object obj15 = default;
												throw obj15;
											}
										}
										array3[3] = typeFromHandle7;
										GameObject val6 = new GameObject("ResetButton", array3);
										bool flag18 = val6 == null;
										array2 = array3;
										num5 = unchecked((nint)null);
										num = unchecked((nint)"ResetButton");
										runtimeTypeHandle = (RuntimeTypeHandle)val6;
										if (!flag18)
										{
											LayoutElement component3 = val6.GetComponent<LayoutElement>();
											bool flag19 = component3 == null;
											array2 = array3;
											num5 = unchecked((nint)null);
											num = 0;
											runtimeTypeHandle = (RuntimeTypeHandle)val6;
											if (!flag19)
											{
												nint num18 = (nint)component3;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1504 @ r8_v26 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
												num5 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1504 @ r8_v26 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
												array2 = (Type[])0;
												component3.ignoreLayout = true;
												Transform transform2 = val6.transform;
												bool flag20 = transform2 == null;
												num = (nint)typeof(RectTransform);
												runtimeTypeHandle = (RuntimeTypeHandle)val6;
												if (!flag20)
												{
													bool flag21 = (object)((object)transform2).GetType() != typeof(RectTransform);
													Transform val7 = null;
													if (!flag21)
													{
														val7 = transform2;
													}
													bool flag22 = val7 == null;
													num7 = (nint)typeof(RectTransform);
													if (flag22)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
														goto IL_0f2f;
													}
													val7.SetParent(row, false);
													((RectTransform)val7).anchorMax = val3;
													((RectTransform)val7).anchorMin = val3;
													((RectTransform)val7).pivot = val3;
													((RectTransform)val7).sizeDelta = val3;
													((RectTransform)val7).anchoredPosition = val3;
													Image component4 = val6.GetComponent<Image>();
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ActionListPanel)+B4]");
													num11 = 0f * 0.5f;
													RoundedSprite.Apply(component4, num11);
													bool flag23 = component4 == null;
													val4 = val3;
													array2 = null;
													num5 = unchecked((nint)null);
													num = 0;
													runtimeTypeHandle = (RuntimeTypeHandle)component4;
													if (!flag23)
													{
														nint num19 = (nint)component4;
														val4 = (Vector2)resetButtonColor;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1582 @ r8_v35 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
														array2 = (Type[])0;
														((Graphic)component4).color = val5;
														Button component5 = val6.GetComponent<Button>();
														runtimeTypeHandle = (RuntimeTypeHandle)(this + 328);
														resetButton = component5;
														bool flag24 = resetButton == null;
														num5 = unchecked((nint)null);
														num = (nint)component5;
														if (!flag24)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45020]");
															val4 = (Vector2)0;
															bool flag25 = resetButton == null;
															num5 = unchecked((nint)null);
															num = (nint)component5;
															runtimeTypeHandle = (RuntimeTypeHandle)resetButton;
															if (!flag25)
															{
																ColorBlock val8 = default;
																((Selectable)resetButton).colors = val8;
																Button val9 = resetButton;
																bool flag26 = resetButton == null;
																array2 = null;
																num5 = unchecked((nint)null);
																num = (nint)(&val8);
																runtimeTypeHandle = (RuntimeTypeHandle)resetButton;
																if (!flag26)
																{
																	UnityAction val10 = () =>
																	{
																		Action action = onReset;
																		if (onReset != null)
																		{
																			IntPtr invoke_impl = ((Delegate)action).invoke_impl;
																			IntPtr method = ((Delegate)action).method;
																			IntPtr method_code = ((Delegate)action).method_code;
																			Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v12 @ rax_v1 (System.IntPtr) (should have been resolved before IL gen)");
																		}
																	};
																	bool flag27 = val9.m_OnClick == null;
																	array2 = (Type[])0;
																	num5 = unchecked((nint)null);
																	num = (nint)this;
																	runtimeTypeHandle = (RuntimeTypeHandle)val10;
																	if (!flag27)
																	{
																		((UnityEvent)val9.m_OnClick).AddListener(val10);
																		ButtonHoverScale buttonHoverScale = val6.AddComponent<ButtonHoverScale>();
																		bool flag28 = buttonHoverScale == null;
																		array2 = null;
																		num5 = unchecked((nint)null);
																		num = 0;
																		runtimeTypeHandle = (RuntimeTypeHandle)val6;
																		if (!flag28)
																		{
																			buttonHoverScale.selectable = (Selectable)(object)resetButton;
																			ButtonLabelDim.AddTo(resetButton);
																			val4 = (Vector2)resetTextColor;
																			Color color = default;
																			Text val11 = CreateLabel("Label", val7, resetFontSize, color);
																			bool flag29 = val11 == null;
																			array2 = (Type[])(object)val7;
																			num5 = resetFontSize;
																			num = unchecked((nint)"Label");
																			runtimeTypeHandle = (RuntimeTypeHandle)this;
																			if (!flag29)
																			{
																				val11.alignment = (TextAnchor)4;
																				RectTransform rectTransform = ((Graphic)val11).rectTransform;
																				nint num20 = (nint)typeof(Vector2);
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v274 @ rcx_v91 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																				nint num21 = 0;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v225 @ rdx_v81 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																				num11 = 0f;
																				bool flag30 = rectTransform == null;
																				array2 = null;
																				num5 = resetFontSize;
																				num = num21;
																				runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
																				if (!flag30)
																				{
																					rectTransform.anchorMin = val3;
																					nint num22 = (nint)typeof(Vector2);
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1657 @ rax_v106 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																					nint num23 = 0;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1658 @ rdx_v83 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
																					num11 = 0f;
																					rectTransform.anchorMax = val3;
																					rectTransform.offsetMax = val3;
																					rectTransform.offsetMin = val3;
																					GameObject gameObject = ((Component)val11).gameObject;
																					bool flag31 = gameObject == null;
																					val4 = val3;
																					array2 = null;
																					num5 = resetFontSize;
																					num = unchecked((nint)null);
																					runtimeTypeHandle = (RuntimeTypeHandle)val11;
																					if (!flag31)
																					{
																						LocalizedText localizedText = gameObject.AddComponent<LocalizedText>();
																						bool flag32 = localizedText == null;
																						val4 = val3;
																						array2 = null;
																						num5 = resetFontSize;
																						num = 0;
																						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
																						if (!flag32)
																						{
																							localizedText.SetKey("sm_reset");
																							SetHeaderTools(null);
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
									}
								}
							}
						}
					}
				}
			}
		}
		throw new NullReferenceException();
		IL_0f2f:
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		throw new IndexOutOfRangeException();
	}

	private Text CreateLabel(string objectName, Transform parent, int fontSize, Color color)
	{
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Transform val = parent;
		int num = fontSize;
		string text = null;
		RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
		if (!flag)
		{
			if ((object)typeFromHandle != null)
			{
				nint num2 = (nint)array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v156 @ rdx_v27 (Il2CppClass<System.Type[]>)+40]");
				text = (string)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj = default;
				bool flag2 = obj == null;
				val = parent;
				num = fontSize;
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
					nint num3 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v316 @ rdx_v25 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					val = parent;
					num = fontSize;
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
					GameObject val2 = new GameObject(objectName, array);
					bool flag4 = val2 == null;
					val = (Transform)(object)array;
					num = 0;
					text = objectName;
					runtimeTypeHandle = (RuntimeTypeHandle)val2;
					if (!flag4)
					{
						Transform transform = val2.transform;
						bool flag5 = transform == null;
						val = (Transform)(object)array;
						num = 0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)val2;
						if (!flag5)
						{
							transform.SetParent(parent, false);
							Text component = val2.GetComponent<Text>();
							Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
							bool flag6 = component == null;
							val = null;
							num = 0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
							if (!flag6)
							{
								component.font = builtinResource;
								component.fontSize = fontSize;
								object obj5 = default;
								((Graphic)component).color = obj5;
								component.alignment = (TextAnchor)3;
								component.horizontalOverflow = (HorizontalWrapMode)1;
								((Graphic)component).raycastTarget = false;
								return component;
							}
						}
					}
					goto IL_0329;
				}
			}
			return (Text)(object)new IndexOutOfRangeException();
		}
		goto IL_0329;
		IL_0329:
		throw new NullReferenceException();
	}

	public ActionListPanel()
	{
		Color val = default;
		partNameColor = val;
		gaugeSize = (Vector2)1124859904;
		levelColor = val;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45770]");
		gaugeBackColor = (Color)0;
		_ = 1098907648;
		headerBottomSpacing = 10f;
		dividerThickness = 2f;
		resetButtonSize = (Vector2)1118568448;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45020]");
		dividerColor = (Color)0;
		_ = 1107820544;
		gaugeFillColor = val;
		resetFontSize = 18;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45730]");
		resetButtonColor = (Color)0;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		resetTextColor = (Color)0;
		footerButtonSize = (Vector2)1124859904;
		_ = 1110966272;
		footerMargin = (Vector2)1098907648;
		_ = 1098907648;
		footerFontSize = 24;
		footerButtonColor = val;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		footerTextColor = (Color)0;
		List<GameObject> list = new List<GameObject>();
		entrySpacers = list;
		((MonoBehaviour)this)..ctor();
	}
}

using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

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

	public static ActionListPanel Instance { get; private set; }

	public bool IsOpen
	{
		get
		{
			//IL_0069: Expected I4, but got Obj
			bool flag = content != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)content != null)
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
			RectTransform rectTransform;
			if (content != null)
			{
				if ((object)content != null)
				{
					Transform transform = content.transform;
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

	public string CurrentPart => currentPart;

	private void Awake()
	{
		Instance = this;
		BuildHeader();
		Hide();
	}

	private void OnDestroy()
	{
		if (Instance == this)
		{
			Instance = null;
		}
	}

	public unsafe void ShowPart(string partKey)
	{
		//IL_06bf: Expected Obj, but got I4
		//IL_02cb: Expected VT, but got Ref
		//IL_0532: Expected VT, but got Ref
		//IL_02eb: Expected Obj, but got I4
		//IL_030a: Unknown result type (might be due to invalid IL or missing references)
		//IL_030f: Expected I4, but got Unknown
		//IL_073c: Expected Obj, but got I4
		//IL_0744: Unknown result type (might be due to invalid IL or missing references)
		//IL_0749: Expected Obj, but got Unknown
		//IL_0763: Expected Obj, but got I4
		//IL_03da: Invalid comparison between VT and I4
		//IL_03e9: Expected VT, but got I4
		//IL_0457: Expected Obj, but got I
		if (currentPart != partKey)
		{
			content.SetActive(value: true);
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
									string message = string.Concat(array);
									Debug.LogWarning(message);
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
			int unlockedLevel = massageStateManager.State.GetUnlockedLevel(partKey);
			num = unlockedLevel;
			num2 = 0;
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
		Action action = (Action)num2;
		bool flag2 = flag;
		string text = partKey;
		List<object>.Enumerator enumerator = default;
		MassageActionInfo massageActionInfo = default;
		string newPart = default;
		int number = default;
		bool demoLocked3 = default;
		Color color = default;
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
					if ((object)DataManager.instance == null)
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
					bool flag14 = ((MassageState)0).IsNewAction(text, massageActionInfo.number);
					flag12 = flag14;
				}
				ActionEntryButton actionEntryButton = UnityEngine.Object.Instantiate(entryPrefab, entryContainer);
				if (massageActionInfo != null)
				{
					if (flag12)
					{
						bool demoLocked2 = massageActionInfo.DemoLocked;
						if ((object)actionEntryButton == null)
						{
							throw new NullReferenceException();
						}
					}
					actionEntryButton.Setup(massageActionInfo.key, flag10, massageActionInfo.level, newPart, number, demoLocked3);
					action = null;
					flag2 = flag;
					text = partKey;
					continue;
				}
				throw new NullReferenceException();
			}
			((List<MassageActionInfo>.Enumerator*)(&enumerator))->Dispose();
			string newKey = "part_" + text;
			partName.SetKey(newKey);
			Text component = partName.GetComponent<Text>();
			component.color = (Color)(&color);
			bool active = (byte)((flag2 ? 1u : 0u) ^ 1u) != 0;
			GameObject gameObject = levelLabel.gameObject;
			gameObject.SetActive(active);
			expGauge.SetActive(active);
			SetHeaderTools(null);
			if (footerButton != null)
			{
				onFooter = action;
				GameObject gameObject2 = footerButton.gameObject;
				gameObject2.SetActive(value: false);
			}
			if (!flag)
			{
				RefreshLevel(text);
			}
			currentPart = text;
			return;
		}
		throw new NullReferenceException();
	}

	public unsafe void ShowCustomEntries(string titleKey, List<CustomEntry> items, Color? titleColor = null, Action onReset = null)
	{
		//IL_0139: Invalid comparison between VT and I4
		//IL_0107: Expected I4, but got Obj
		//IL_0191: Expected VT, but got Ref
		if ((object)content != null)
		{
			content.SetActive(value: true);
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
					ActionEntryButton actionEntryButton = UnityEngine.Object.Instantiate(entryPrefab, entryContainer);
					if ((object)actionEntryButton != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
						actionEntryButton.SetupCustom(text, onClick, (byte)(int)text != 0, suffix, onPress, onRelease);
						continue;
					}
					throw new NullReferenceException();
				}
				enumerator.Dispose();
				if ((object)partName != null)
				{
					partName.SetKey(titleKey);
					if ((Color)titleColor != (Color)(object)0)
					{
					}
					if ((object)partName != null)
					{
						Text component = partName.GetComponent<Text>();
						if ((object)component != null)
						{
							Color color = default;
							component.color = (Color)(&color);
							if ((object)levelLabel != null)
							{
								GameObject gameObject = levelLabel.gameObject;
								if ((object)gameObject != null)
								{
									gameObject.SetActive(value: false);
									if ((object)expGauge != null)
									{
										expGauge.SetActive(value: false);
										Action headerTools = default;
										SetHeaderTools(headerTools);
										if (!(footerButton != null))
										{
											goto IL_02b0;
										}
										onFooter = null;
										if ((object)footerButton != null)
										{
											GameObject gameObject2 = footerButton.gameObject;
											if ((object)gameObject2 != null)
											{
												gameObject2.SetActive(value: false);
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
		if (key != null && footerButton == null)
		{
			BuildFooterButton();
		}
		if (footerButton != null)
		{
			onFooter = onClick;
			GameObject gameObject = footerButton.gameObject;
			bool flag = key == null;
			bool active = !flag;
			gameObject.SetActive(active);
			if (key != null)
			{
				footerLabel.SetKey(key);
				footerButton.interactable = interactable;
			}
		}
	}

	public void SetFooterInteractable(bool interactable)
	{
		if (footerButton != null)
		{
			footerButton.interactable = interactable;
		}
	}

	private unsafe void BuildFooterButton()
	{
		//IL_0045: Expected VT, but got Obj
		//IL_0070: Expected VT, but got Obj
		//IL_0108: Expected VT, but got Obj
		//IL_00a3: Expected I, but got Obj
		//IL_00b3: Expected Obj, but got I
		//IL_00d9: Expected VT, but got Obj
		//IL_019b: Expected VT, but got Obj
		//IL_0136: Expected I, but got Obj
		//IL_0146: Expected Obj, but got I
		//IL_022e: Expected VT, but got Obj
		//IL_01c9: Expected I, but got Obj
		//IL_01d9: Expected Obj, but got I
		//IL_02fb: Expected VT, but got Obj
		//IL_025c: Expected I, but got Obj
		//IL_026c: Expected Obj, but got I
		//IL_0334: Expected Obj, but got I
		//IL_0344: Expected VT, but got Obj
		//IL_035a: Expected I, but got Obj
		//IL_037a: Expected Obj, but got I
		//IL_041c: Expected VT, but got Obj
		//IL_0457: Expected VT, but got Obj
		//IL_09b2: Expected I, but got Obj
		//IL_0529: Expected Obj, but got I
		//IL_0536: Expected VT, but got Obj
		//IL_054c: Expected I, but got Obj
		//IL_0566: Expected Obj, but got I
		//IL_0573: Expected VT, but got Ref
		//IL_0586: Unknown result type (might be due to invalid IL or missing references)
		//IL_058b: Expected VT, but got Unknown
		//IL_05e1: Expected VT, but got I
		//IL_060d: Expected VT, but got Obj
		//IL_062a: Expected VT, but got Ref
		//IL_0656: Expected Obj, but got Ref
		//IL_0665: Expected VT, but got Obj
		//IL_06b1: Expected Obj, but got I
		//IL_06b9: Expected VT, but got Obj
		//IL_0709: Expected Obj, but got I
		//IL_0716: Expected VT, but got Obj
		//IL_0799: Expected VT, but got Obj
		//IL_09ce: Expected I, but got Obj
		//IL_09ee: Expected F4, but got I
		//IL_0a05: Expected Obj, but got I
		//IL_0a18: Expected VT, but got Obj
		//IL_0a34: Expected I, but got Obj
		//IL_0a54: Expected F4, but got I
		//IL_0a73: Expected Obj, but got I
		//IL_0a86: Expected VT, but got Obj
		//IL_0aa2: Expected I, but got Obj
		//IL_0ac9: Expected Obj, but got I
		//IL_0adc: Expected VT, but got Obj
		//IL_085b: Expected Obj, but got VT
		//IL_0868: Expected VT, but got Obj
		//IL_08be: Expected VT, but got Obj
		if (!(content != null))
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
			GameObject gameObject = new GameObject("FooterButton", array);
			bool flag6 = (object)gameObject == null;
			int num5 = 0;
			text = "FooterButton";
			array2 = array;
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag6)
			{
				LayoutElement component = gameObject.GetComponent<LayoutElement>();
				bool flag7 = (object)component == null;
				num5 = 0;
				text = (string)0;
				array2 = array;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag7)
				{
					nint num6 = (nint)component;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1098 @ r8_v11 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
					num5 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1098 @ r8_v11 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
					array2 = (Type[])0;
					component.ignoreLayout = true;
					Transform transform = gameObject.transform;
					bool flag8 = (object)transform == null;
					Transform transform2 = null;
					if (!flag8)
					{
						bool flag9 = (object)transform.GetType() != typeof(RectTransform);
						transform2 = null;
						if (!flag9)
						{
							transform2 = transform;
						}
						bool flag10 = (object)transform2 == null;
						nint num7 = (nint)typeof(RectTransform);
						if (flag10)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							throw new IndexOutOfRangeException();
						}
					}
					bool flag11 = (object)content == null;
					text = (string)(object)typeof(RectTransform);
					runtimeTypeHandle = (RuntimeTypeHandle)content;
					if (!flag11)
					{
						Transform parent = content.transform;
						bool flag12 = (object)transform2 == null;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)content;
						if (!flag12)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).sizeDelta = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							Image component2 = gameObject.GetComponent<Image>();
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ActionListPanel)+E0]");
							float radius = 0f * 0.5f;
							RoundedSprite.Apply(component2, radius);
							bool flag13 = (object)component2 == null;
							Vector2 vector2 = vector;
							num5 = 0;
							text = (string)0;
							array2 = null;
							runtimeTypeHandle = (RuntimeTypeHandle)component2;
							if (!flag13)
							{
								nint num8 = (nint)component2;
								vector2 = (Vector2)footerButtonColor;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1187 @ r8_v20 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
								array2 = (Type[])0;
								object obj9 = default;
								component2.color = (Color)(&obj9);
								Button component3 = gameObject.GetComponent<Button>();
								runtimeTypeHandle = (RuntimeTypeHandle)(this + 344);
								footerButton = component3;
								bool flag14 = (object)footerButton == null;
								num5 = 0;
								text = (string)(object)component3;
								if (!flag14)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45760]");
									vector2 = (Vector2)0;
									bool flag15 = (object)footerButton == null;
									num5 = 0;
									text = (string)(object)component3;
									runtimeTypeHandle = (RuntimeTypeHandle)footerButton;
									if (!flag15)
									{
										ColorBlock colorBlock = default;
										footerButton.colors = (ColorBlock)(&colorBlock);
										Button button = footerButton;
										bool flag16 = (object)footerButton == null;
										num5 = 0;
										text = (string)(&colorBlock);
										array2 = null;
										runtimeTypeHandle = (RuntimeTypeHandle)footerButton;
										if (!flag16)
										{
											UnityAction unityAction = () =>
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
											bool flag17 = button.onClick == null;
											num5 = 0;
											text = (string)(object)this;
											array2 = (Type[])0;
											runtimeTypeHandle = (RuntimeTypeHandle)unityAction;
											if (!flag17)
											{
												button.onClick.AddListener(unityAction);
												ButtonHoverScale buttonHoverScale = gameObject.AddComponent<ButtonHoverScale>();
												bool flag18 = (object)buttonHoverScale == null;
												num5 = 0;
												text = (string)0;
												array2 = null;
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
												if (!flag18)
												{
													buttonHoverScale.selectable = footerButton;
													ButtonLabelDim.AddTo(footerButton);
													vector2 = (Vector2)footerTextColor;
													num5 = footerFontSize;
													Color color = default;
													Text text2 = CreateLabel("Label", transform2, footerFontSize, color);
													bool flag19 = (object)text2 == null;
													text = "Label";
													array2 = (Type[])(object)transform2;
													runtimeTypeHandle = (RuntimeTypeHandle)this;
													if (!flag19)
													{
														text2.alignment = TextAnchor.MiddleCenter;
														text2.fontStyle = FontStyle.Bold;
														RectTransform rectTransform = text2.rectTransform;
														nint num9 = (nint)typeof(Vector2);
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v468 @ rcx_v61 (Il2CppClass<UnityEngine.Vector2>)+B8]");
														nint num10 = 0;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v423 @ rdx_v53 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
														radius = 0f;
														bool flag20 = (object)rectTransform == null;
														text = (string)num10;
														array2 = null;
														runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
														if (!flag20)
														{
															rectTransform.anchorMin = vector;
															RectTransform rectTransform2 = text2.rectTransform;
															nint num11 = (nint)typeof(Vector2);
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v469 @ rcx_v65 (Il2CppClass<UnityEngine.Vector2>)+B8]");
															nint num12 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v424 @ rdx_v56 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
															radius = 0f;
															bool flag21 = (object)rectTransform2 == null;
															vector2 = vector;
															text = (string)num12;
															array2 = null;
															runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
															if (!flag21)
															{
																rectTransform2.anchorMax = vector;
																RectTransform rectTransform3 = text2.rectTransform;
																RectTransform rectTransform4 = text2.rectTransform;
																nint num13 = (nint)typeof(Vector2);
																bool flag22 = (object)rectTransform4 == null;
																vector2 = vector;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v470 @ rcx_v70 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																text = (string)0;
																array2 = null;
																runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
																if (!flag22)
																{
																	rectTransform4.offsetMax = vector;
																	bool flag23 = (object)rectTransform3 == null;
																	vector2 = vector;
																	text = (string)vector;
																	array2 = null;
																	runtimeTypeHandle = (RuntimeTypeHandle)rectTransform4;
																	if (!flag23)
																	{
																		rectTransform3.offsetMin = vector;
																		GameObject gameObject2 = text2.gameObject;
																		bool flag24 = (object)gameObject2 == null;
																		vector2 = vector;
																		text = null;
																		array2 = null;
																		runtimeTypeHandle = (RuntimeTypeHandle)text2;
																		if (!flag24)
																		{
																			LocalizedText localizedText = gameObject2.AddComponent<LocalizedText>();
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
		if (resetButton != null)
		{
			resetButton.interactable = interactable;
		}
	}

	private void SetHeaderTools(Action reset)
	{
		onReset = reset;
		bool flag = reset == null;
		bool active = !flag;
		if (divider != null)
		{
			divider.SetActive(active);
		}
		if (resetButton != null)
		{
			GameObject gameObject = resetButton.gameObject;
			gameObject.SetActive(active);
			resetButton.interactable = false;
		}
	}

	private unsafe void SetTitleColor(Color color)
	{
		//IL_0026: Expected VT, but got Ref
		Text component = partName.GetComponent<Text>();
		object obj = default;
		component.color = (Color)(&obj);
	}

	private void SetLevelVisible(bool visible)
	{
		GameObject gameObject = levelLabel.gameObject;
		gameObject.SetActive(visible);
		expGauge.SetActive(visible);
	}

	public void Hide()
	{
		ClearEntries();
		currentPart = null;
		if (content != null)
		{
			content.SetActive(value: false);
		}
	}

	private void RefreshLevel(string partKey)
	{
		//IL_0123: Expected F4, but got I4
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
		if (currentFont != null)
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
		RectTransform rectTransform = expFill.rectTransform;
		Vector2 anchorMax = default;
		rectTransform.anchorMax = anchorMax;
		bool flag = num2 < 0f;
		bool flag2 = num2 == 0f;
		bool flag3 = !flag;
		bool flag4 = !flag2;
		bool flag5 = flag4 & flag3;
		expFill.enabled = flag5;
	}

	private unsafe void ClearEntries()
	{
		//IL_0031: Expected Obj, but got I4
		//IL_003a: Expected Obj, but got I4
		//IL_0195: Expected VT, but got Ref
		//IL_0233: Expected Obj, but got I
		//IL_012d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0132: Expected Obj, but got Unknown
		Component component = entryContainer;
		if ((object)entryContainer != null)
		{
			ActionEntryButton[] componentsInChildren = entryContainer.GetComponentsInChildren<ActionEntryButton>(includeInactive: true);
			bool flag = componentsInChildren == null;
			object obj = 0;
			object obj2 = 0;
			Component component2 = entryContainer;
			if (!flag)
			{
				List<object>.Enumerator enumerator = default;
				GameObject gameObject3 = default;
				while (true)
				{
					if ((nint)obj2 < componentsInChildren.Length)
					{
						bool flag2 = (nint)obj >= componentsInChildren.Length;
						component = component2;
						if (!flag2)
						{
							bool flag3 = (object)componentsInChildren[obj] == null;
							component = component2;
							if (flag3)
							{
								break;
							}
							GameObject gameObject = componentsInChildren[obj].gameObject;
							bool flag4 = (object)gameObject == null;
							component = componentsInChildren[obj];
							if (flag4)
							{
								break;
							}
							gameObject.SetActive(value: false);
							GameObject gameObject2 = componentsInChildren[obj].gameObject;
							UnityEngine.Object.Destroy(gameObject2);
							obj++;
							obj2 = obj;
							component2 = (Component)(object)gameObject2;
							continue;
						}
						throw new IndexOutOfRangeException();
					}
					bool flag5 = entrySpacers == null;
					component = component2;
					if (flag5)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
					while (enumerator.MoveNext())
					{
						bool flag6 = (object)gameObject3 == null;
						List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
						if (!flag6)
						{
							gameObject3.SetActive(value: false);
							UnityEngine.Object.Destroy(gameObject3);
							continue;
						}
						throw new NullReferenceException();
					}
					((List<GameObject>.Enumerator*)(&enumerator))->Dispose();
					component = (Component)(object)entrySpacers;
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
						IntPtr cachedPtr = ((UnityEngine.Object)component).m_CachedPtr;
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
		//IL_0031: Expected I, but got Obj
		//IL_05fa: Expected I, but got Obj
		//IL_0608: Expected I, but got Obj
		//IL_009c: Expected I, but got Obj
		//IL_0627: Expected Obj, but got I
		//IL_00c6: Expected VT, but got Obj
		//IL_00e3: Expected I, but got Obj
		//IL_00b2: Expected I, but got Obj
		//IL_0113: Expected I, but got Obj
		//IL_0129: Expected I, but got Obj
		//IL_01c5: Expected VT, but got Obj
		//IL_01e2: Expected I, but got Obj
		//IL_01f8: Expected I, but got Obj
		//IL_02b9: Expected I, but got Obj
		//IL_02c2: Expected I, but got Obj
		//IL_0301: Expected I, but got Obj
		//IL_0306: Expected I, but got Obj
		//IL_035b: Expected I, but got Obj
		//IL_03b7: Expected I, but got Obj
		//IL_03db: Expected I, but got Obj
		//IL_03f8: Expected F4, but got VT
		//IL_0405: Expected F4, but got VT
		//IL_040d: Expected I, but got Obj
		//IL_041d: Expected Obj, but got I
		//IL_044f: Expected F4, but got I4
		//IL_045c: Expected I, but got Obj
		//IL_04a1: Expected I, but got Obj
		//IL_04ae: Expected Obj, but got I4
		//IL_04cb: Expected F4, but got I4
		//IL_0576: Expected F4, but got I4
		//IL_0591: Expected I, but got Obj
		Component component = entryPrefab;
		bool flag = (object)entryPrefab == null;
		IntPtr intPtr = default;
		nint num = intPtr;
		IndexOutOfRangeException ex;
		if (!flag)
		{
			Transform transform = entryPrefab.transform;
			bool flag2 = (object)transform == null;
			num = (nint)typeof(RectTransform);
			if (!flag2)
			{
				bool flag3 = (object)transform.GetType() != typeof(RectTransform);
				Transform transform2 = null;
				if (!flag3)
				{
					transform2 = transform;
				}
				bool flag4 = (object)transform2 == null;
				nint num2 = unchecked((nint)null);
				nint num3 = (nint)typeof(RectTransform);
				ex = (IndexOutOfRangeException)(object)transform;
				if (flag4)
				{
					goto IL_0689;
				}
				bool flag5 = (object)transform.GetType() != typeof(RectTransform);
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
				component = (Component)(object)typeof(RectTransform);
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
						component = (Component)(object)typeFromHandle;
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
							GameObject gameObject = new GameObject("EntrySpacer", array);
							bool flag13 = (object)gameObject == null;
							array2 = array;
							num2 = unchecked((nint)null);
							num = unchecked((nint)"EntrySpacer");
							component = (Component)(object)gameObject;
							if (!flag13)
							{
								Transform transform3 = gameObject.transform;
								bool flag14 = (object)transform3 == null;
								array2 = array;
								num2 = unchecked((nint)null);
								num = unchecked((nint)null);
								component = (Component)(object)gameObject;
								if (!flag14)
								{
									transform3.SetParent(entryContainer, worldPositionStays: false);
									RectTransform component2 = gameObject.GetComponent<RectTransform>();
									bool flag15 = (object)component2 == null;
									array2 = null;
									num2 = unchecked((nint)null);
									num = 0;
									component = (Component)(object)gameObject;
									if (!flag15)
									{
										Vector2 vector = default;
										component2.sizeDelta = vector;
										LayoutElement component3 = gameObject.GetComponent<LayoutElement>();
										bool flag16 = (object)component3 == null;
										Vector2 vector2 = vector;
										array2 = null;
										num2 = unchecked((nint)null);
										num = 0;
										component = (Component)(object)gameObject;
										if (!flag16)
										{
											nint num7 = (nint)component3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v566 @ r8_v10 (Il2CppClass<UnityEngine.UI.LayoutElement>)+398]");
											num = 0;
											component3.preferredHeight = (float)vector;
											component3.minHeight = (float)vector;
											nint num8 = (nint)component3;
											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v577 @ r8_v14 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3E0]");
											array2 = (Type[])0;
											component3.flexibleHeight = 0f;
											List<object> list = (List<object>)(object)entrySpacers;
											bool flag17 = entrySpacers == null;
											float num9 = 0f;
											vector2 = vector;
											num2 = unchecked((nint)null);
											component = (Component)(object)entrySpacers;
											if (!flag17)
											{
												int version = list._version + 1;
												list._version = version;
												num = (nint)list._items;
												array2 = (Type[])list._size;
												bool flag18 = list._items == null;
												num9 = 0f;
												vector2 = vector;
												num2 = 0;
												component = (Component)(object)entrySpacers;
												if (!flag18)
												{
													int size = list._size;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v236 @ rdx_v5 (Il2CppClass<UnityEngine.RectTransform>)+18]");
													if ((nint)size >= (nint)0)
													{
														((List<object>)(object)entrySpacers).AddWithResize((object)gameObject);
														return;
													}
													int size2 = list._size + 1;
													list._size = size2;
													int size3 = list._size;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v236 @ rdx_v5 (Il2CppClass<UnityEngine.RectTransform>)+18]");
													bool flag19 = (nint)size3 >= (nint)0;
													num9 = 0f;
													vector2 = vector;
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
		//IL_0014: Expected VT, but got Obj
		//IL_003a: Expected VT, but got Obj
		//IL_00cd: Expected VT, but got Obj
		//IL_006d: Expected I, but got Obj
		//IL_007d: Expected Obj, but got I
		//IL_009e: Expected VT, but got Obj
		//IL_015b: Expected VT, but got Obj
		//IL_00fb: Expected I, but got Obj
		//IL_010b: Expected Obj, but got I
		//IL_0223: Expected VT, but got Obj
		//IL_0189: Expected I, but got Obj
		//IL_0199: Expected Obj, but got I
		//IL_026b: Expected VT, but got Obj
		//IL_02c9: Expected VT, but got Obj
		//IL_0315: Expected Obj, but got I
		//IL_031d: Expected VT, but got Obj
		//IL_03db: Expected Obj, but got I
		//IL_03e3: Expected VT, but got Obj
		//IL_043b: Expected Obj, but got I
		//IL_0443: Expected VT, but got Obj
		//IL_04dd: Expected VT, but got Obj
		//IL_0524: Expected VT, but got Obj
		//IL_05bd: Expected VT, but got Obj
		//IL_05f3: Expected VT, but got Obj
		//IL_0696: Expected VT, but got Obj
		//IL_0626: Expected I, but got Obj
		//IL_0636: Expected Obj, but got I
		//IL_0734: Expected VT, but got Obj
		//IL_06c4: Expected I, but got Obj
		//IL_06d4: Expected Obj, but got I
		//IL_0814: Expected VT, but got Obj
		//IL_0762: Expected I, but got Obj
		//IL_0772: Expected Obj, but got I
		//IL_0876: Expected VT, but got Obj
		//IL_08dd: Expected Obj, but got I
		//IL_08e5: Expected VT, but got Obj
		//IL_08fb: Expected I, but got Obj
		//IL_0925: Expected Obj, but got I
		//IL_0932: Expected VT, but got Ref
		//IL_095c: Expected Obj, but got I
		//IL_0964: Expected VT, but got Obj
		//IL_097a: Expected I, but got Obj
		//IL_099a: Expected Obj, but got I
		//IL_09d2: Expected Obj, but got I
		//IL_09da: Expected VT, but got Obj
		//IL_09f7: Expected F4, but got VT
		//IL_09ff: Expected I, but got Obj
		//IL_0a0f: Expected F4, but got I
		//IL_0a1f: Expected Obj, but got I
		//IL_0a34: Expected F4, but got I
		//IL_0a51: Expected VT, but got Obj
		//IL_0a7c: Expected VT, but got Obj
		//IL_0b49: Expected VT, but got Obj
		//IL_0aaf: Expected I, but got Obj
		//IL_0abf: Expected Obj, but got I
		//IL_0ba3: Expected VT, but got Obj
		//IL_1557: Expected I, but got Obj
		//IL_1577: Expected F4, but got I
		//IL_159c: Expected Obj, but got I
		//IL_15aa: Expected VT, but got Obj
		//IL_0c09: Expected VT, but got Obj
		//IL_0c53: Expected VT, but got Obj
		//IL_0d05: Expected VT, but got Obj
		//IL_0c86: Expected I, but got Obj
		//IL_0c96: Expected Obj, but got I
		//IL_0dfd: Expected VT, but got Obj
		//IL_0d33: Expected I, but got Obj
		//IL_0d43: Expected Obj, but got I
		//IL_0e68: Expected VT, but got Obj
		//IL_0eae: Expected VT, but got Obj
		//IL_0f1b: Expected Obj, but got I
		//IL_0f2f: Expected VT, but got Obj
		//IL_0f5a: Expected Obj, but got Ref
		//IL_0f85: Expected Obj, but got I
		//IL_0fc1: Expected VT, but got Obj
		//IL_163e: Expected I, but got Obj
		//IL_165e: Expected F4, but got I
		//IL_167e: Expected Obj, but got I
		//IL_168c: Expected VT, but got Obj
		//IL_16cc: Expected I, but got Obj
		//IL_16ec: Expected F4, but got I
		//IL_1012: Expected VT, but got Obj
		//IL_105b: Expected VT, but got Obj
		//IL_110c: Expected VT, but got Obj
		//IL_108e: Expected I, but got Obj
		//IL_109e: Expected Obj, but got I
		//IL_1202: Expected VT, but got Obj
		//IL_113a: Expected I, but got Obj
		//IL_114a: Expected Obj, but got I
		//IL_125a: Expected VT, but got Obj
		//IL_12c8: Expected VT, but got Obj
		//IL_1333: Expected Obj, but got I
		//IL_133b: Expected VT, but got Obj
		//IL_139b: Expected Obj, but got I
		//IL_13a3: Expected VT, but got Obj
		//IL_13b9: Expected I, but got Obj
		//IL_13c9: Expected Obj, but got I
		//IL_13ef: Expected I, but got Obj
		//IL_13ff: Expected Obj, but got I
		//IL_140f: Expected Obj, but got I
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
			GameObject gameObject = new GameObject("PartHeader", array);
			bool flag5 = (object)gameObject == null;
			Type[] array2 = array;
			int num4 = 0;
			text = "PartHeader";
			runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
			if (!flag5)
			{
				Transform transform = gameObject.transform;
				bool flag6 = (object)transform == null;
				array2 = array;
				num4 = 0;
				text = null;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag6)
				{
					transform.SetParent(entryContainer, worldPositionStays: false);
					Transform transform2 = gameObject.transform;
					bool flag7 = (object)transform2 == null;
					array2 = null;
					num4 = 0;
					text = null;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag7)
					{
						transform2.SetAsFirstSibling();
						HorizontalLayoutGroup component = gameObject.GetComponent<HorizontalLayoutGroup>();
						bool flag8 = (object)component == null;
						array2 = null;
						num4 = 0;
						text = (string)0;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag8)
						{
							component.childAlignment = TextAnchor.MiddleLeft;
							float num5 = headerSpacing;
							component.spacing = headerSpacing;
							component.childControlWidth = true;
							component.childControlHeight = true;
							component.childForceExpandWidth = false;
							component.childForceExpandHeight = false;
							float num6 = (float)headerFontSize * 1.6f;
							RectTransform component2 = gameObject.GetComponent<RectTransform>();
							bool flag9 = (object)component2 == null;
							array2 = null;
							num4 = 0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
							if (!flag9)
							{
								Vector2 vector = default;
								component2.sizeDelta = vector;
								LayoutElement component3 = gameObject.GetComponent<LayoutElement>();
								bool flag10 = (object)component3 == null;
								Vector2 vector2 = vector;
								array2 = null;
								num4 = 0;
								text = (string)0;
								runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
								if (!flag10)
								{
									component3.preferredWidth = headerWidth;
									component3.preferredHeight = num6;
									Transform transform3 = gameObject.transform;
									vector2 = (Vector2)partNameColor;
									num4 = headerFontSize;
									Color color = default;
									Text text2 = CreateLabel("PartName", transform3, headerFontSize, color);
									bool flag11 = (object)text2 == null;
									num5 = num6;
									array2 = (Type[])(object)transform3;
									text = "PartName";
									runtimeTypeHandle = (RuntimeTypeHandle)this;
									if (!flag11)
									{
										GameObject gameObject2 = text2.gameObject;
										bool flag12 = (object)gameObject2 == null;
										num5 = num6;
										array2 = (Type[])(object)transform3;
										text = null;
										runtimeTypeHandle = (RuntimeTypeHandle)text2;
										if (!flag12)
										{
											LocalizedText localizedText = gameObject2.AddComponent<LocalizedText>();
											partName = localizedText;
											Transform transform4 = gameObject.transform;
											vector2 = (Vector2)levelColor;
											num4 = levelFontSize;
											Text text3 = CreateLabel("Level", transform4, levelFontSize, color);
											levelLabel = text3;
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
												GameObject gameObject3 = new GameObject("ExpGauge", array3);
												bool flag17 = (object)gameObject3 == null;
												num5 = num6;
												array2 = array3;
												num4 = 0;
												text = "ExpGauge";
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
												if (!flag17)
												{
													Transform transform5 = gameObject3.transform;
													Transform parent = gameObject.transform;
													bool flag18 = (object)transform5 == null;
													num5 = num6;
													array2 = array3;
													num4 = 0;
													text = null;
													runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
													if (!flag18)
													{
														transform5.SetParent(parent, worldPositionStays: false);
														expGauge = gameObject3;
														Image component4 = gameObject3.GetComponent<Image>();
														bool flag19 = (object)component4 == null;
														num5 = num6;
														array2 = null;
														num4 = 0;
														text = (string)0;
														runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
														if (!flag19)
														{
															nint num10 = (nint)component4;
															vector2 = (Vector2)gaugeBackColor;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1653 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
															num4 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1653 @ r8_v31 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
															array2 = (Type[])0;
															Vector2 vector3 = default;
															component4.color = (Color)(&vector3);
															Image component5 = gameObject3.GetComponent<Image>();
															bool flag20 = (object)component5 == null;
															num5 = num6;
															text = (string)0;
															runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
															if (!flag20)
															{
																nint num11 = (nint)component5;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1657 @ r8_v33 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
																num4 = 0;
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1657 @ r8_v33 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
																array2 = (Type[])0;
																component5.raycastTarget = false;
																LayoutElement component6 = gameObject3.GetComponent<LayoutElement>();
																bool flag21 = (object)component6 == null;
																num5 = num6;
																text = (string)0;
																runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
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
																		GameObject gameObject4 = new GameObject("FillArea", array4);
																		bool flag24 = (object)gameObject4 == null;
																		array2 = array4;
																		num4 = 0;
																		text = "FillArea";
																		runtimeTypeHandle = (RuntimeTypeHandle)gameObject4;
																		if (!flag24)
																		{
																			Transform transform6 = gameObject4.transform;
																			Transform parent2 = gameObject3.transform;
																			bool flag25 = (object)transform6 == null;
																			array2 = array4;
																			num4 = 0;
																			text = null;
																			runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
																			if (!flag25)
																			{
																				transform6.SetParent(parent2, worldPositionStays: false);
																				RectTransform component7 = gameObject4.GetComponent<RectTransform>();
																				nint num14 = (nint)typeof(Vector2);
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v312 @ rcx_v99 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																				nint num15 = 0;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v225 @ rdx_v88 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																				num5 = 0f;
																				bool flag26 = (object)component7 == null;
																				array2 = null;
																				num4 = 0;
																				text = (string)num15;
																				runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
																				if (!flag26)
																				{
																					component7.anchorMin = vector;
																					component7.anchorMax = vector;
																					component7.offsetMin = vector;
																					component7.offsetMax = vector;
																					Type[] array5 = new Type[2];
																					Type typeFromHandle8 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																					bool flag27 = array5 == null;
																					vector2 = vector;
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
																							vector2 = vector;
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
																							vector2 = vector;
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
																						GameObject gameObject5 = new GameObject("Fill", array5);
																						bool flag30 = (object)gameObject5 == null;
																						vector2 = vector;
																						num5 = -2f;
																						array2 = array5;
																						num4 = 0;
																						text = "Fill";
																						runtimeTypeHandle = (RuntimeTypeHandle)gameObject5;
																						if (!flag30)
																						{
																							Transform transform7 = gameObject5.transform;
																							Transform parent3 = gameObject4.transform;
																							bool flag31 = (object)transform7 == null;
																							vector2 = vector;
																							num5 = -2f;
																							array2 = array5;
																							num4 = 0;
																							text = null;
																							runtimeTypeHandle = (RuntimeTypeHandle)gameObject4;
																							if (!flag31)
																							{
																								transform7.SetParent(parent3, worldPositionStays: false);
																								Image image = (expFill = gameObject5.GetComponent<Image>());
																								runtimeTypeHandle = (RuntimeTypeHandle)expFill;
																								bool flag32 = (object)expFill == null;
																								vector2 = vector;
																								num5 = -2f;
																								array2 = null;
																								num4 = 0;
																								text = (string)(object)image;
																								if (!flag32)
																								{
																									IntPtr value = runtimeTypeHandle.value;
																									vector2 = (Vector2)gaugeFillColor;
																									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1840 @ r8_v47 (System.IntPtr)+2B0]");
																									array2 = (Type[])0;
																									Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1840 @ r8_v47 (System.IntPtr)+2A8] (should have been resolved before IL gen)");
																									runtimeTypeHandle = (RuntimeTypeHandle)expFill;
																									bool flag33 = (object)expFill == null;
																									num5 = -2f;
																									num4 = 0;
																									text = (string)(&vector3);
																									if (!flag33)
																									{
																										IntPtr value2 = runtimeTypeHandle.value;
																										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1842 @ r8_v49 (System.IntPtr)+2D0]");
																										array2 = (Type[])0;
																										Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1842 @ r8_v49 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
																										bool flag34 = (object)expFill == null;
																										num5 = -2f;
																										num4 = 0;
																										text = null;
																										runtimeTypeHandle = (RuntimeTypeHandle)expFill;
																										if (!flag34)
																										{
																											RectTransform rectTransform = expFill.rectTransform;
																											nint num18 = (nint)typeof(Vector2);
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v313 @ rcx_v124 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																											nint num19 = 0;
																											Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v226 @ rdx_v109 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																											num5 = 0f;
																											bool flag35 = (object)rectTransform == null;
																											num4 = 0;
																											text = (string)num19;
																											runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
																											if (!flag35)
																											{
																												rectTransform.anchorMin = vector;
																												rectTransform.anchorMax = vector;
																												rectTransform.offsetMin = vector;
																												nint num20 = (nint)typeof(Vector2);
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1939 @ rax_v146 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																												nint num21 = 0;
																												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1940 @ rcx_v132 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																												num5 = 0f;
																												rectTransform.offsetMax = vector;
																												Transform row = gameObject.transform;
																												BuildHeaderTools(row, num6);
																												Type[] array6 = new Type[2];
																												Type typeFromHandle10 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
																												bool flag36 = array6 == null;
																												float num22 = num6;
																												vector2 = vector;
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
																														vector2 = vector;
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
																														vector2 = vector;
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
																													GameObject gameObject6 = new GameObject("HeaderSpacer", array6);
																													bool flag39 = (object)gameObject6 == null;
																													num22 = num6;
																													vector2 = vector;
																													array2 = array6;
																													num4 = 0;
																													text = "HeaderSpacer";
																													runtimeTypeHandle = (RuntimeTypeHandle)gameObject6;
																													if (!flag39)
																													{
																														Transform transform8 = gameObject6.transform;
																														bool flag40 = (object)transform8 == null;
																														num22 = num6;
																														vector2 = vector;
																														array2 = array6;
																														num4 = 0;
																														text = null;
																														runtimeTypeHandle = (RuntimeTypeHandle)gameObject6;
																														if (!flag40)
																														{
																															transform8.SetParent(entryContainer, worldPositionStays: false);
																															Transform transform9 = gameObject6.transform;
																															bool flag41 = (object)transform9 == null;
																															num22 = num6;
																															vector2 = vector;
																															array2 = null;
																															num4 = 0;
																															text = null;
																															runtimeTypeHandle = (RuntimeTypeHandle)gameObject6;
																															if (!flag41)
																															{
																																transform9.SetSiblingIndex(1);
																																RectTransform component8 = gameObject6.GetComponent<RectTransform>();
																																num5 = headerBottomSpacing;
																																bool flag42 = (object)component8 == null;
																																num22 = num6;
																																vector2 = vector;
																																array2 = null;
																																num4 = 0;
																																text = (string)0;
																																runtimeTypeHandle = (RuntimeTypeHandle)gameObject6;
																																if (!flag42)
																																{
																																	component8.sizeDelta = vector;
																																	LayoutElement component9 = gameObject6.GetComponent<LayoutElement>();
																																	bool flag43 = (object)component9 == null;
																																	num22 = num6;
																																	vector2 = vector;
																																	array2 = null;
																																	num4 = 0;
																																	text = (string)0;
																																	runtimeTypeHandle = (RuntimeTypeHandle)gameObject6;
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
		//IL_0014: Expected VT, but got Obj
		//IL_002c: Expected I, but got Obj
		//IL_003a: Expected VT, but got Obj
		//IL_00cd: Expected VT, but got Obj
		//IL_006d: Expected I, but got Obj
		//IL_009e: Expected VT, but got Obj
		//IL_015b: Expected VT, but got Obj
		//IL_00fb: Expected I, but got Obj
		//IL_010b: Expected Obj, but got I
		//IL_0189: Expected I, but got Obj
		//IL_0199: Expected Obj, but got I
		//IL_021f: Expected I, but got Obj
		//IL_0227: Expected I, but got Obj
		//IL_0231: Expected VT, but got Obj
		//IL_026a: Expected I, but got Obj
		//IL_027a: Expected VT, but got Obj
		//IL_0290: Expected I, but got Obj
		//IL_02b0: Expected Obj, but got I
		//IL_02e2: Expected VT, but got Obj
		//IL_031c: Expected I, but got Obj
		//IL_0326: Expected VT, but got Obj
		//IL_0d3d: Expected I, but got Obj
		//IL_03d2: Unknown result type (might be due to invalid IL or missing references)
		//IL_03d7: Expected Obj, but got Unknown
		//IL_043d: Expected I, but got Obj
		//IL_0445: Expected I, but got VT
		//IL_044f: Expected VT, but got Obj
		//IL_048d: Expected I, but got Obj
		//IL_049d: Expected VT, but got Obj
		//IL_04b3: Expected I, but got Obj
		//IL_04da: Expected VT, but got Ref
		//IL_04e2: Expected I, but got Obj
		//IL_04f2: Expected Obj, but got I
		//IL_051d: Expected VT, but got Obj
		//IL_053a: Expected I, but got Obj
		//IL_0548: Expected VT, but got Obj
		//IL_05db: Expected VT, but got Obj
		//IL_057b: Expected I, but got Obj
		//IL_058b: Expected Obj, but got I
		//IL_0669: Expected VT, but got Obj
		//IL_0609: Expected I, but got Obj
		//IL_0619: Expected Obj, but got I
		//IL_06f7: Expected VT, but got Obj
		//IL_0697: Expected I, but got Obj
		//IL_06a7: Expected Obj, but got I
		//IL_07aa: Expected I, but got Obj
		//IL_07b3: Expected I, but got Obj
		//IL_07bb: Expected VT, but got Obj
		//IL_0725: Expected I, but got Obj
		//IL_0735: Expected Obj, but got I
		//IL_07f2: Expected I, but got Obj
		//IL_0800: Expected VT, but got Obj
		//IL_0816: Expected I, but got Obj
		//IL_0836: Expected Obj, but got I
		//IL_086e: Expected I, but got Obj
		//IL_0876: Expected VT, but got Obj
		//IL_0dfc: Expected I, but got Obj
		//IL_0936: Expected I, but got Obj
		//IL_0944: Expected VT, but got Obj
		//IL_095a: Expected I, but got Obj
		//IL_0974: Expected Obj, but got I
		//IL_0981: Expected VT, but got Ref
		//IL_0994: Unknown result type (might be due to invalid IL or missing references)
		//IL_0999: Expected VT, but got Unknown
		//IL_09bf: Expected I, but got Obj
		//IL_09c7: Expected I, but got Obj
		//IL_09eb: Expected VT, but got I
		//IL_0a01: Expected I, but got Obj
		//IL_0a09: Expected I, but got Obj
		//IL_0a13: Expected VT, but got Obj
		//IL_0a30: Expected VT, but got Ref
		//IL_0a55: Expected I, but got Obj
		//IL_0a67: Expected VT, but got Obj
		//IL_0aa5: Expected Obj, but got I
		//IL_0aaa: Expected I, but got Obj
		//IL_0aaf: Expected I, but got Obj
		//IL_0ab7: Expected VT, but got Obj
		//IL_0b02: Expected I, but got Obj
		//IL_0b10: Expected VT, but got Obj
		//IL_0b8e: Expected I, but got Obj
		//IL_0b93: Expected VT, but got Obj
		//IL_0e61: Expected I, but got Obj
		//IL_0e81: Expected F4, but got I
		//IL_0eb5: Expected VT, but got Obj
		//IL_0ed1: Expected I, but got Obj
		//IL_0ef1: Expected F4, but got I
		//IL_0c03: Expected I, but got Obj
		//IL_0c0b: Expected VT, but got Obj
		//IL_0c5a: Expected VT, but got Obj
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
			GameObject gameObject = (divider = new GameObject("Divider", array));
			bool flag5 = (object)divider == null;
			Type[] array2 = array;
			nint num5 = unchecked((nint)null);
			num = (nint)gameObject;
			runtimeTypeHandle = (RuntimeTypeHandle)divider;
			if (!flag5)
			{
				LayoutElement component = divider.GetComponent<LayoutElement>();
				bool flag6 = (object)component == null;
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
					bool flag7 = (object)divider == null;
					num = 1;
					runtimeTypeHandle = (RuntimeTypeHandle)divider;
					if (!flag7)
					{
						Transform transform = divider.transform;
						bool flag8 = (object)transform == null;
						num = (nint)typeof(RectTransform);
						runtimeTypeHandle = (RuntimeTypeHandle)divider;
						if (!flag8)
						{
							bool flag9 = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag9)
							{
								transform2 = transform;
							}
							bool flag10 = (object)transform2 == null;
							nint num7 = (nint)typeof(RectTransform);
							if (flag10)
							{
								goto IL_0f2f;
							}
							transform2.SetParent(row, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).sizeDelta = vector;
							float num8 = headerBottomSpacing;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
							object obj6 = num8 ^ 0;
							float num9 = dividerThickness * 0.5f;
							float num10 = (float)obj6 * 0.5f;
							float num11 = num10 + num9;
							((RectTransform)transform2).anchoredPosition = vector;
							bool flag11 = (object)divider == null;
							Vector2 vector2 = vector;
							array2 = null;
							num5 = unchecked((nint)null);
							num = (nint)vector;
							runtimeTypeHandle = (RuntimeTypeHandle)divider;
							if (!flag11)
							{
								Image component2 = divider.GetComponent<Image>();
								bool flag12 = (object)component2 == null;
								vector2 = vector;
								array2 = null;
								num5 = unchecked((nint)null);
								num = 0;
								runtimeTypeHandle = (RuntimeTypeHandle)divider;
								if (!flag12)
								{
									nint num12 = (nint)component2;
									vector2 = (Vector2)dividerColor;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1380 @ r8_v21 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
									num5 = 0;
									Vector2 vector3 = default;
									component2.color = (Color)(&vector3);
									nint num13 = (nint)component2;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1385 @ r8_v23 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
									array2 = (Type[])0;
									component2.raycastTarget = false;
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
										GameObject gameObject2 = new GameObject("ResetButton", array3);
										bool flag18 = (object)gameObject2 == null;
										array2 = array3;
										num5 = unchecked((nint)null);
										num = unchecked((nint)"ResetButton");
										runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
										if (!flag18)
										{
											LayoutElement component3 = gameObject2.GetComponent<LayoutElement>();
											bool flag19 = (object)component3 == null;
											array2 = array3;
											num5 = unchecked((nint)null);
											num = 0;
											runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
											if (!flag19)
											{
												nint num18 = (nint)component3;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1504 @ r8_v26 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8]");
												num5 = 0;
												Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1504 @ r8_v26 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300]");
												array2 = (Type[])0;
												component3.ignoreLayout = true;
												Transform transform3 = gameObject2.transform;
												bool flag20 = (object)transform3 == null;
												num = (nint)typeof(RectTransform);
												runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
												if (!flag20)
												{
													bool flag21 = (object)transform3.GetType() != typeof(RectTransform);
													Transform transform4 = null;
													if (!flag21)
													{
														transform4 = transform3;
													}
													bool flag22 = (object)transform4 == null;
													num7 = (nint)typeof(RectTransform);
													if (flag22)
													{
														Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
														goto IL_0f2f;
													}
													transform4.SetParent(row, worldPositionStays: false);
													((RectTransform)transform4).anchorMax = vector;
													((RectTransform)transform4).anchorMin = vector;
													((RectTransform)transform4).pivot = vector;
													((RectTransform)transform4).sizeDelta = vector;
													((RectTransform)transform4).anchoredPosition = vector;
													Image component4 = gameObject2.GetComponent<Image>();
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (ActionListPanel)+B4]");
													num11 = 0f * 0.5f;
													RoundedSprite.Apply(component4, num11);
													bool flag23 = (object)component4 == null;
													vector2 = vector;
													array2 = null;
													num5 = unchecked((nint)null);
													num = 0;
													runtimeTypeHandle = (RuntimeTypeHandle)component4;
													if (!flag23)
													{
														nint num19 = (nint)component4;
														vector2 = (Vector2)resetButtonColor;
														Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1582 @ r8_v35 (Il2CppClass<UnityEngine.UI.Image>)+2B0]");
														array2 = (Type[])0;
														component4.color = (Color)(&vector3);
														Button component5 = gameObject2.GetComponent<Button>();
														runtimeTypeHandle = (RuntimeTypeHandle)(this + 328);
														resetButton = component5;
														bool flag24 = (object)resetButton == null;
														num5 = unchecked((nint)null);
														num = (nint)component5;
														if (!flag24)
														{
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45020]");
															vector2 = (Vector2)0;
															bool flag25 = (object)resetButton == null;
															num5 = unchecked((nint)null);
															num = (nint)component5;
															runtimeTypeHandle = (RuntimeTypeHandle)resetButton;
															if (!flag25)
															{
																ColorBlock colorBlock = default;
																resetButton.colors = (ColorBlock)(&colorBlock);
																Button button = resetButton;
																bool flag26 = (object)resetButton == null;
																array2 = null;
																num5 = unchecked((nint)null);
																num = (nint)(&colorBlock);
																runtimeTypeHandle = (RuntimeTypeHandle)resetButton;
																if (!flag26)
																{
																	UnityAction unityAction = () =>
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
																	bool flag27 = button.onClick == null;
																	array2 = (Type[])0;
																	num5 = unchecked((nint)null);
																	num = (nint)this;
																	runtimeTypeHandle = (RuntimeTypeHandle)unityAction;
																	if (!flag27)
																	{
																		button.onClick.AddListener(unityAction);
																		ButtonHoverScale buttonHoverScale = gameObject2.AddComponent<ButtonHoverScale>();
																		bool flag28 = (object)buttonHoverScale == null;
																		array2 = null;
																		num5 = unchecked((nint)null);
																		num = 0;
																		runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
																		if (!flag28)
																		{
																			buttonHoverScale.selectable = resetButton;
																			ButtonLabelDim.AddTo(resetButton);
																			vector2 = (Vector2)resetTextColor;
																			Color color = default;
																			Text text = CreateLabel("Label", transform4, resetFontSize, color);
																			bool flag29 = (object)text == null;
																			array2 = (Type[])(object)transform4;
																			num5 = resetFontSize;
																			num = unchecked((nint)"Label");
																			runtimeTypeHandle = (RuntimeTypeHandle)this;
																			if (!flag29)
																			{
																				text.alignment = TextAnchor.MiddleCenter;
																				RectTransform rectTransform = text.rectTransform;
																				nint num20 = (nint)typeof(Vector2);
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v274 @ rcx_v91 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																				nint num21 = 0;
																				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v225 @ rdx_v81 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
																				num11 = 0f;
																				bool flag30 = (object)rectTransform == null;
																				array2 = null;
																				num5 = resetFontSize;
																				num = num21;
																				runtimeTypeHandle = (RuntimeTypeHandle)typeof(Vector2);
																				if (!flag30)
																				{
																					rectTransform.anchorMin = vector;
																					nint num22 = (nint)typeof(Vector2);
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1657 @ rax_v106 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																					nint num23 = 0;
																					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1658 @ rdx_v83 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
																					num11 = 0f;
																					rectTransform.anchorMax = vector;
																					rectTransform.offsetMax = vector;
																					rectTransform.offsetMin = vector;
																					GameObject gameObject3 = text.gameObject;
																					bool flag31 = (object)gameObject3 == null;
																					vector2 = vector;
																					array2 = null;
																					num5 = resetFontSize;
																					num = unchecked((nint)null);
																					runtimeTypeHandle = (RuntimeTypeHandle)text;
																					if (!flag31)
																					{
																						LocalizedText localizedText = gameObject3.AddComponent<LocalizedText>();
																						bool flag32 = (object)localizedText == null;
																						vector2 = vector;
																						array2 = null;
																						num5 = resetFontSize;
																						num = 0;
																						runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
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

	private unsafe Text CreateLabel(string objectName, Transform parent, int fontSize, Color color)
	{
		//IL_0014: Expected VT, but got Obj
		//IL_004a: Expected VT, but got Obj
		//IL_007d: Expected I, but got Obj
		//IL_008d: Expected Obj, but got I
		//IL_00be: Expected VT, but got Obj
		//IL_010f: Expected VT, but got Obj
		//IL_013d: Expected I, but got Obj
		//IL_014d: Expected Obj, but got I
		//IL_0207: Expected VT, but got Obj
		//IL_024f: Expected VT, but got Obj
		//IL_02b2: Expected Obj, but got I
		//IL_02bb: Expected VT, but got Obj
		//IL_02f5: Expected VT, but got Ref
		Type[] array = new Type[2];
		Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
		bool flag = array == null;
		Transform transform = parent;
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
				transform = parent;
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
					transform = parent;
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
					GameObject gameObject = new GameObject(objectName, array);
					bool flag4 = (object)gameObject == null;
					transform = (Transform)(object)array;
					num = 0;
					text = objectName;
					runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
					if (!flag4)
					{
						Transform transform2 = gameObject.transform;
						bool flag5 = (object)transform2 == null;
						transform = (Transform)(object)array;
						num = 0;
						text = null;
						runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
						if (!flag5)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Text component = gameObject.GetComponent<Text>();
							Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
							bool flag6 = (object)component == null;
							transform = null;
							num = 0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)"LegacyRuntime.ttf";
							if (!flag6)
							{
								component.font = builtinResource;
								component.fontSize = fontSize;
								object obj5 = default;
								component.color = (Color)(&obj5);
								component.alignment = TextAnchor.MiddleLeft;
								component.horizontalOverflow = HorizontalWrapMode.Overflow;
								component.raycastTarget = false;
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
		//IL_004d: Expected VT, but got I4
		//IL_0069: Expected VT, but got I
		//IL_0090: Expected VT, but got I4
		//IL_00a2: Expected VT, but got I
		//IL_00cf: Expected VT, but got I
		//IL_00e1: Expected VT, but got I
		//IL_00ec: Expected VT, but got I4
		//IL_00fd: Expected VT, but got I4
		//IL_012a: Expected VT, but got I
		Color color = default;
		partNameColor = color;
		gaugeSize = (Vector2)1124859904;
		levelColor = color;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45770]");
		gaugeBackColor = (Color)0;
		_ = 1098907648;
		headerBottomSpacing = 10f;
		dividerThickness = 2f;
		resetButtonSize = (Vector2)1118568448;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45020]");
		dividerColor = (Color)0;
		_ = 1107820544;
		gaugeFillColor = color;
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
		footerButtonColor = color;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
		footerTextColor = (Color)0;
		List<GameObject> list = new List<GameObject>();
		entrySpacers = list;
	}
}

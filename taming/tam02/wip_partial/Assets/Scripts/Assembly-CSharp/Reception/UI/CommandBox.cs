using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace Reception.UI
{
	public class CommandBox : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CApplySelectionDeferred_003Ed__22 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public CommandBox _003C_003E4__this;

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
			public _003CApplySelectionDeferred_003Ed__22(int _003C_003E1__state)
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
				//IL_0031: Expected I4, but got I8
				//IL_007a: Expected I4, but got I8
				//IL_00bd: Expected I4, but got Obj
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this == null)
					{
						NullReferenceException ex = new NullReferenceException();
						return (byte)(int)ex != 0;
					}
					_003C_003E4__this.ApplySelection();
				}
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
		}

		[Header("Setup")]
		public RectTransform buttonContainer;

		public GameObject buttonTemplate;

		private List<CommandButton> activeButtons;

		private Stack<MenuDefinition> menuStack;

		private const float DefaultInputLockSeconds = 3f;

		private float inputLockUntil;

		public ScrollRect scrollRect;

		public MenuDefinition CurrentMenu { get; private set; }

		public int SelectedIndex { get; private set; }

		public bool IsInputLocked
		{
			get
			{
				//IL_0133: Expected I4, but got Obj
				//IL_00a8: Expected Obj, but got I
				//IL_00b8: Unknown result type (might be due to invalid IL or missing references)
				//IL_00bd: Expected Obj, but got Unknown
				float time = Time.time;
				if (inputLockUntil > time)
				{
					return true;
				}
				bool flag = SystemLog.Instance != null;
				if (!flag)
				{
					return flag;
				}
				SystemLog systemLog = SystemLog.Instance;
				if ((object)SystemLog.Instance != null)
				{
					List<SystemLog.PendingLog> pendingLogs = systemLog.pendingLogs;
					if (systemLog.pendingLogs != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						nint num = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						object obj = num ^ 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						object obj2 = 0 & obj;
						bool flag2 = (nint)obj2 < 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						bool flag3 = (nint)0 < (nint)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rax_v11 (System.Collections.Generic.List`1<Reception.UI.SystemLog+PendingLog>)+18]");
						bool flag4 = (nint)0 == 0;
						bool flag5 = flag3 == flag2;
						bool flag6 = !flag4;
						return flag6 & flag5;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}

		public void LockInput(float seconds = -1f)
		{
			float num = inputLockUntil;
			float time = Time.time;
			bool flag = !(3f < seconds);
			float num2 = 3f;
			if (!flag)
			{
				num2 = seconds;
			}
			float num3 = time + num2;
			if (num < num3)
			{
				num = num3;
			}
			inputLockUntil = num;
		}

		private void Awake()
		{
			if (buttonTemplate != null)
			{
				buttonTemplate.SetActive(value: false);
			}
		}

		private void Start()
		{
			MenuDefinition mainMenu = MenuRegistry.GetMainMenu();
			ShowMenu(mainMenu, pushToStack: false);
		}

		private void Update()
		{
			//IL_04bf: Expected Obj, but got I4
			//IL_04e4: Expected Obj, but got I4
			//IL_015a: Expected Obj, but got I4
			//IL_0509: Expected Obj, but got I4
			//IL_052e: Expected Obj, but got I4
			//IL_0553: Expected Obj, but got I4
			//IL_0578: Expected Obj, but got I4
			//IL_059d: Expected Obj, but got I4
			//IL_05cd: Expected Obj, but got I4
			ChoiceUI choiceUI = ChoiceUI.Instance;
			if ((object)ChoiceUI.Instance == null || !choiceUI.isActive)
			{
				GameStateManager gameStateManager = GameStateManager.Instance;
				if ((object)GameStateManager.Instance != null)
				{
					GameState gameState = gameStateManager.State;
					if (gameStateManager.State != null && gameState.currentMasturbation <= MasturbationType.None && !gameState.isAssShaking && !gameState.isInSex)
					{
						bool flag = string.IsNullOrEmpty(gameState.ongoingCommandId);
						MenuDefinition menuDefinition = CurrentMenu;
						string text = ((CurrentMenu == null) ? null : menuDefinition.menuId);
						bool flag2 = text == "ongoing";
						MenuDefinition menu;
						bool flag4;
						if (!flag && !flag2)
						{
							menuStack.Clear();
							menu = MenuRegistry.GetOngoingMenu();
						}
						else
						{
							object obj = flag & flag2;
							bool flag3 = obj == null;
							flag4 = false;
							if (flag3)
							{
								goto IL_068f;
							}
							menuStack.Clear();
							menu = MenuRegistry.GetMainMenu();
						}
						ShowMenu(menu, pushToStack: false);
						flag4 = false;
					}
				}
			}
			goto IL_068f;
			IL_068f:
			GameStateManager gameStateManager2 = GameStateManager.Instance;
			bool flag5 = (object)GameStateManager.Instance == null;
			GameState gameState2 = null;
			if (!flag5)
			{
				GameState gameState3 = gameStateManager2.State;
				bool flag6 = gameStateManager2.State == null;
				gameState2 = gameStateManager2.State;
				if (!flag6)
				{
					bool isOrgasming = gameState3.isOrgasming;
					gameState2 = gameStateManager2.State;
					if (isOrgasming)
					{
						goto IL_060c;
					}
				}
			}
			ChoiceUI choiceUI2 = ChoiceUI.Instance;
			if ((object)ChoiceUI.Instance != null && choiceUI2.isActive)
			{
				if (Input.anyKeyDown && !Input.GetKeyDown(KeyCode.LeftArrow) && !Input.GetKeyDown(KeyCode.RightArrow) && !Input.GetKeyDown(KeyCode.Return) && !Input.GetKeyDown(KeyCode.KeypadEnter) && !Input.GetKeyDown(KeyCode.Z))
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433460");
					SfxManager sfxManager = default;
					sfxManager?.PlayBack();
				}
				return;
			}
			if (gameState2.isBlowjobInProgress)
			{
				goto IL_060c;
			}
			PlayerActionSequencer playerActionSequencer = PlayerActionSequencer.Instance;
			bool flag7;
			if ((object)PlayerActionSequencer.Instance != null && playerActionSequencer.IsBusy)
			{
				if (!Input.GetKeyDown(KeyCode.UpArrow) && !Input.GetKeyDown(KeyCode.DownArrow) && !Input.GetKeyDown(KeyCode.Return) && !Input.GetKeyDown(KeyCode.KeypadEnter) && !Input.GetKeyDown(KeyCode.Z) && !Input.GetKeyDown(KeyCode.X) && !Input.GetKeyDown(KeyCode.Escape))
				{
					flag7 = Input.GetMouseButtonDown(1);
					goto IL_061a;
				}
				goto IL_0709;
			}
			if (!IsInputLocked)
			{
				HandleKeyboardInput();
				if (Input.GetMouseButtonDown(1))
				{
					GoBack();
				}
				return;
			}
			bool keyDownInt = Input.GetKeyDown(KeyCode.UpArrow);
			object obj2 = 0;
			if (!keyDownInt)
			{
				bool keyDownInt2 = Input.GetKeyDown(KeyCode.DownArrow);
				obj2 = 0;
				if (!keyDownInt2)
				{
					bool keyDownInt3 = Input.GetKeyDown(KeyCode.Return);
					obj2 = 0;
					if (!keyDownInt3)
					{
						bool keyDownInt4 = Input.GetKeyDown(KeyCode.KeypadEnter);
						obj2 = 0;
						if (!keyDownInt4)
						{
							bool keyDownInt5 = Input.GetKeyDown(KeyCode.Z);
							obj2 = 0;
							if (!keyDownInt5)
							{
								bool keyDownInt6 = Input.GetKeyDown(KeyCode.X);
								obj2 = 0;
								if (!keyDownInt6)
								{
									bool keyDownInt7 = Input.GetKeyDown(KeyCode.Escape);
									obj2 = 0;
									if (!keyDownInt7)
									{
										bool mouseButtonDown = Input.GetMouseButtonDown(1);
										bool flag8 = !mouseButtonDown;
										obj2 = 0;
										if (flag8)
										{
											return;
										}
									}
								}
							}
						}
					}
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433460");
			SfxManager sfxManager2 = default;
			sfxManager2?.PlayBack();
			return;
			IL_0709:
			if ((object)SfxManager.Instance != null)
			{
				SfxManager.Instance.PlayBack();
			}
			return;
			IL_061a:
			if (!flag7)
			{
				return;
			}
			goto IL_0709;
			IL_060c:
			flag7 = Input.anyKeyDown;
			goto IL_061a;
		}

		private void CheckOngoingState()
		{
			//IL_0150: Expected Obj, but got I4
			//IL_0112: Expected Obj, but got I4
			ChoiceUI choiceUI = ChoiceUI.Instance;
			if ((object)ChoiceUI.Instance != null && choiceUI.isActive)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			if ((object)GameStateManager.Instance == null)
			{
				return;
			}
			GameState gameState = gameStateManager.State;
			if (gameStateManager.State == null || gameState.currentMasturbation > MasturbationType.None || gameState.isAssShaking || gameState.isInSex)
			{
				return;
			}
			bool flag = string.IsNullOrEmpty(gameState.ongoingCommandId);
			string text = (string)(object)CurrentMenu;
			if (CurrentMenu != null)
			{
				text = (string)text.Length;
			}
			bool flag2 = text == "ongoing";
			MenuDefinition menu;
			if (!flag && !flag2)
			{
				menuStack.Clear();
				menu = MenuRegistry.GetOngoingMenu();
			}
			else
			{
				object obj = flag & flag2;
				if (obj == null)
				{
					return;
				}
				menuStack.Clear();
				menu = MenuRegistry.GetMainMenu();
			}
			ShowMenu(menu, pushToStack: false);
		}

		public void ShowMenu(MenuDefinition menu, bool pushToStack = true)
		{
			if (menu == null)
			{
				return;
			}
			if (pushToStack && CurrentMenu != null)
			{
				((Stack<object>)(object)menuStack).Push((object)CurrentMenu);
			}
			ClearButtons();
			CurrentMenu = menu;
			SelectedIndex = 0;
			int num = 0;
			int num2 = 0;
			while (true)
			{
				List<MenuEntry> entries = menu.entries;
				if (num2 >= entries._size)
				{
					break;
				}
				MenuEntry menuEntry = menu.entries[num];
				GameObject gameObject = UnityEngine.Object.Instantiate(buttonTemplate, buttonContainer);
				gameObject.SetActive(value: true);
				string text = "Btn_" + menuEntry.id;
				gameObject.name = text;
				CommandButton component = gameObject.GetComponent<CommandButton>();
				if (component != null)
				{
					bool flag = CommandRegistry.Get(menuEntry.id)?.isContinuous ?? false;
					bool flag2 = !flag;
					bool isContinuous = !flag2;
					component.SetData(menuEntry.labelKey, menuEntry.costSeconds, isContinuous);
					int capturedIndex = num;
					Action onClick = () =>
					{
						OnButtonClicked(capturedIndex);
					};
					component.OnClick = onClick;
					activeButtons.Add(component);
				}
				num++;
				num2 = num;
			}
			_003CApplySelectionDeferred_003Ed__22 obj = new _003CApplySelectionDeferred_003Ed__22(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine coroutine = StartCoroutine(obj);
		}

		[IteratorStateMachine(typeof(_003CApplySelectionDeferred_003Ed__22))]
		private IEnumerator ApplySelectionDeferred()
		{
			_003CApplySelectionDeferred_003Ed__22 obj = new _003CApplySelectionDeferred_003Ed__22(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		public void GoBack()
		{
			Stack<MenuDefinition> stack = menuStack;
			if (stack._size != 0)
			{
				if ((object)SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayBack();
				}
				object menu = ((Stack<object>)(object)menuStack).Pop();
				ShowMenu((MenuDefinition)menu, pushToStack: false);
			}
		}

		private unsafe void ClearButtons()
		{
			//IL_00ec: Expected I4, but got Obj
			//IL_00ec: Expected Obj, but got I
			bool flag = activeButtons == null;
			CommandBox commandBox = this;
			if (!flag)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				UnityEngine.Object obj = default;
				while (enumerator.MoveNext())
				{
					if (obj != null)
					{
						if ((object)obj == null)
						{
							throw new NullReferenceException();
						}
						GameObject obj2 = ((Component)obj).gameObject;
						UnityEngine.Object.Destroy(obj2);
					}
				}
				((List<CommandButton>.Enumerator*)(&enumerator))->Dispose();
				commandBox = (CommandBox)(object)activeButtons;
				if (activeButtons != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v77 @ rcx_v3 (Reception.UI.CommandBox)+1C]");
					_ = (nint)0 + (nint)1;
					((MonoBehaviour)commandBox).m_CancellationTokenSource = null;
					if ((nint)((MonoBehaviour)commandBox).m_CancellationTokenSource > 0)
					{
						Array.Clear((Array)(nint)((UnityEngine.Object)commandBox).m_CachedPtr, 0, (int)((MonoBehaviour)commandBox).m_CancellationTokenSource);
					}
					return;
				}
			}
			throw new NullReferenceException();
		}

		public void RefreshMainMenuIfShown()
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A693C]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			MenuDefinition menuDefinition = CurrentMenu;
			string text = ((CurrentMenu == null) ? null : menuDefinition.menuId);
			if (text == "main")
			{
				MenuDefinition mainMenu = MenuRegistry.GetMainMenu();
				ShowMenu(mainMenu, pushToStack: false);
			}
		}

		private void HandleKeyboardInput()
		{
			//IL_0188: Expected Obj, but got I4
			//IL_0195: Unknown result type (might be due to invalid IL or missing references)
			//IL_019a: Expected Obj, but got Unknown
			//IL_01a7: Unknown result type (might be due to invalid IL or missing references)
			//IL_01ac: Expected I4, but got Unknown
			List<CommandButton> list = activeButtons;
			if (list._size == 0)
			{
				return;
			}
			if (!Input.GetKeyDown(KeyCode.UpArrow))
			{
				if (!Input.GetKeyDown(KeyCode.DownArrow))
				{
					if (!Input.GetKeyDown(KeyCode.Return) && !Input.GetKeyDown(KeyCode.KeypadEnter) && !Input.GetKeyDown(KeyCode.Z))
					{
						if (Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.X))
						{
							GoBack();
						}
					}
					else if (SelectedIndex >= 0)
					{
						List<CommandButton> list2 = activeButtons;
						if (SelectedIndex < list2._size)
						{
							OnButtonClicked(SelectedIndex);
						}
					}
				}
				else
				{
					MoveSelection(1);
				}
				return;
			}
			List<CommandButton> list3 = activeButtons;
			if (list3._size != 0)
			{
				object obj = SelectedIndex - 1;
				object obj2 = obj + list3._size;
				int num = obj2 % list3._size;
				SelectedIndex = num;
				ApplySelection();
				if ((object)SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayCursor();
				}
			}
		}

		private void HandleMouseInput()
		{
			if (Input.GetMouseButtonDown(1))
			{
				GoBack();
			}
		}

		private void MoveSelection(int delta)
		{
			//IL_003b: Expected Obj, but got I4
			//IL_0043: Unknown result type (might be due to invalid IL or missing references)
			//IL_0048: Expected Obj, but got Unknown
			//IL_0055: Unknown result type (might be due to invalid IL or missing references)
			//IL_005a: Expected I4, but got Unknown
			List<CommandButton> list = activeButtons;
			if (list._size != 0)
			{
				object obj = SelectedIndex + list._size;
				object obj2 = obj + delta;
				int num = obj2 % list._size;
				SelectedIndex = num;
				ApplySelection();
				if ((object)SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayCursor();
				}
			}
		}

		private void ConfirmSelection()
		{
			if (SelectedIndex >= 0)
			{
				List<CommandButton> list = activeButtons;
				if (SelectedIndex < list._size)
				{
					OnButtonClicked(SelectedIndex);
				}
			}
		}

		private void ApplySelection()
		{
			//IL_0050: Expected Obj, but got I4
			List<CommandButton> list = activeButtons;
			int num = 0;
			for (int num2 = 0; num2 < list._size; num2 = num)
			{
				CommandButton commandButton = activeButtons[num];
				object obj = num - SelectedIndex;
				bool flag = obj == null;
				commandButton.hasAppliedOnce = true;
				bool instant = !commandButton.hasAppliedOnce;
				if (commandButton.isSelected != flag || !commandButton.hasAppliedOnce)
				{
					commandButton.isSelected = flag;
					commandButton.ApplyVisual(flag, instant);
				}
				list = activeButtons;
				num++;
			}
			if (scrollRect != null && SelectedIndex >= 0)
			{
				List<CommandButton> list2 = activeButtons;
				if (SelectedIndex < list2._size)
				{
					CommandButton btn = activeButtons[SelectedIndex];
					ScrollToButton(btn);
				}
			}
		}

		private void ScrollToButton(CommandButton btn)
		{
			//IL_0082: Unknown result type (might be due to invalid IL or missing references)
			//IL_0087: Expected Obj, but got Unknown
			//IL_015d: Invalid comparison between F4 and Obj
			if (!(btn != null) || !(this.scrollRect != null))
			{
				return;
			}
			ScrollRect scrollRect = this.scrollRect;
			RectTransform component = btn.GetComponent<RectTransform>();
			Vector2 anchoredPosition = component.anchoredPosition;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44D70]");
			object obj2 = default;
			object obj = obj2 ^ 0;
			Rect rect = component.rect;
			ScrollRect scrollRect2 = this.scrollRect;
			float num = rect.height + (float)obj;
			Rect rect2 = scrollRect2.m_Viewport.rect;
			Rect rect3 = scrollRect.m_Content.rect;
			if (!(rect2.height < rect3.height))
			{
				return;
			}
			float verticalNormalizedPosition = this.scrollRect.verticalNormalizedPosition;
			float num2 = rect3.height - rect2.height;
			float num3 = 1f - verticalNormalizedPosition;
			float num4 = num3 * num2;
			ScrollRect scrollRect3;
			float verticalNormalizedPosition2;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num4) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
			{
				float num5 = num4 + rect2.height;
				if (!(num > num5))
				{
					return;
				}
				scrollRect3 = this.scrollRect;
				float num6 = num - rect2.height;
				float num7 = rect3.height - rect2.height;
				float num8 = num6 / num7;
				verticalNormalizedPosition2 = 1f - num8;
			}
			else
			{
				scrollRect3 = this.scrollRect;
				float num9 = rect3.height - rect2.height;
				float num10 = (float)obj / num9;
				verticalNormalizedPosition2 = 1f - num10;
			}
			scrollRect3.verticalNormalizedPosition = verticalNormalizedPosition2;
		}

		private void OnButtonClicked(int index)
		{
			//IL_01d1: Expected Obj, but got I
			if (index < 0)
			{
				return;
			}
			List<CommandButton> list = activeButtons;
			if (index >= list._size || CurrentMenu == null)
			{
				return;
			}
			MenuDefinition menuDefinition = CurrentMenu;
			List<MenuEntry> entries = menuDefinition.entries;
			if (index >= entries._size)
			{
				return;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433420");
			object obj = default;
			int num;
			if (obj != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v210 @ rax_v7+20]");
				bool flag = (nint)0 == 0;
				num = index;
				if (!flag)
				{
					goto IL_00eb;
				}
			}
			bool isInputLocked = IsInputLocked;
			num = 0;
			if (isInputLocked)
			{
				goto IL_00eb;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804332D0");
			object obj2 = default;
			if (obj2 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v245 @ rax_v9+58]");
				bool flag2 = (nint)0 != 0;
				num = 0;
				if (flag2)
				{
					goto IL_00eb;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E250");
			object obj3 = default;
			if (obj3 != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v325 @ rax_v10+20]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v325 @ rax_v10+20]");
				if ((nint)0 != 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v246 @ rax_v20+5C]");
					bool flag3 = (nint)0 != 0;
					num = 0;
					if (!flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v246 @ rax_v20+C7]");
						bool flag4 = (nint)0 != 0;
						num = 0;
						if (!flag4)
						{
							goto IL_0258;
						}
					}
					goto IL_00eb;
				}
			}
			goto IL_0258;
			IL_0258:
			bool flag5 = SelectedIndex == index;
			int num2 = 0;
			if (!flag5)
			{
				SelectedIndex = index;
				ApplySelection();
				num2 = 0;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433460");
			SfxManager sfxManager = default;
			sfxManager?.PlayConfirm();
			MenuDefinition menuDefinition2 = CurrentMenu;
			MenuEntry menuEntry = menuDefinition2.entries[index];
			HandleEntryClick(menuEntry.id);
			return;
			IL_00eb:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433460");
			SfxManager sfxManager2 = default;
			sfxManager2?.PlayBack();
		}

		private static bool BlockedByState(GameState state, string entryId)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A6943]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			if (state != null && state.isAfterOrgasm)
			{
				bool flag = entryId == "main.wait";
				if (!flag && (state.isInSex == flag || !(entryId == "main.touch")))
				{
					return true;
				}
			}
			return false;
		}

		private void HandleEntryClick(string entryId)
		{
			//IL_03da: Expected Obj, but got I4
			//IL_01ef: Expected Obj, but got I4
			//IL_02b0: Expected Obj, but got I4
			//IL_081d: Expected Obj, but got I4
			//IL_0418: Expected Obj, but got I4
			//IL_0854: Expected Obj, but got I4
			//IL_088b: Expected Obj, but got I4
			//IL_0442: Expected Obj, but got I4
			//IL_05f2: Expected Obj, but got I4
			//IL_05fb: Expected I4, but got Obj
			//IL_04fa: Unknown result type (might be due to invalid IL or missing references)
			//IL_04ff: Expected I4, but got Unknown
			//IL_0620: Expected Obj, but got I4
			//IL_0674: Expected F4, but got I4
			//IL_099e: Expected F4, but got I4
			PlayerActionSequencer playerActionSequencer = PlayerActionSequencer.Instance;
			if ((object)PlayerActionSequencer.Instance != null && playerActionSequencer.IsBusy)
			{
				return;
			}
			GameStateManager gameStateManager = GameStateManager.Instance;
			GameState gameState2;
			SfxManager sfxManager;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				bool flag = gameStateManager.State == null;
				gameState2 = gameStateManager.State;
				if (!flag)
				{
					if (!gameState.isBlowjobInProgress)
					{
						bool flag2 = !gameState.isOrgasming;
						gameState2 = gameStateManager.State;
						if (flag2)
						{
							goto IL_0cd9;
						}
					}
					bool flag3 = entryId != "main.masturbate";
					bool flag4 = !flag3;
					gameState2 = gameStateManager.State;
					if (!flag4)
					{
						sfxManager = SfxManager.Instance;
						if ((object)SfxManager.Instance != null)
						{
							goto IL_0d1c;
						}
						return;
					}
				}
			}
			else
			{
				gameState2 = null;
			}
			goto IL_0cd9;
			IL_0d1c:
			sfxManager.PlayBack();
			return;
			IL_0bcd:
			menuStack.Clear();
			MenuDefinition mainMenu = MenuRegistry.GetMainMenu();
			ShowMenu(mainMenu, pushToStack: false);
			return;
			IL_0229:
			CommandExecutor commandExecutor = null;
			goto IL_0d4e;
			IL_0bbd:
			LockInput();
			goto IL_0bcd;
			IL_0d4e:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433460");
			SfxManager sfxManager2 = default;
			if ((object)sfxManager2 == null)
			{
				return;
			}
			sfxManager = sfxManager2;
			goto IL_0d1c;
			IL_0d2a:
			string text;
			if (entryId != text)
			{
				goto IL_078e;
			}
			goto IL_09f3;
			IL_09f3:
			GoBack();
			return;
			IL_0cd9:
			string message = "[CommandBox] click: " + entryId;
			Debug.Log(message);
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180552BE0");
			object obj = default;
			MenuDefinition menu;
			if ((nint)obj > 1912448349)
			{
				if ((long)obj > 3037181223L)
				{
					if ((long)obj == 3388498797L)
					{
						if (entryId == "main.outfit")
						{
							bool flag5 = BlockedByState(gameState2, "main.outfit");
							object obj2 = 0;
							string text2 = "main.outfit";
							if (!flag5)
							{
								menu = BuildOutfitMenu();
								goto IL_0215;
							}
							goto IL_0229;
						}
					}
					else if ((long)obj == 4074256421L)
					{
						if (entryId == "main.touch")
						{
							bool flag6 = BlockedByState(gameState2, "main.touch");
							object obj2 = 0;
							string text2 = "main.touch";
							if (!flag6)
							{
								menu = BuildTouchMenu();
								goto IL_0215;
							}
							goto IL_0229;
						}
					}
					else if ((long)obj == 4248324906L && entryId == "main.order")
					{
						menu = BuildOrderMenu();
						goto IL_0215;
					}
				}
				else
				{
					if ((long)obj == 2633399888L)
					{
						text = "touch.cancel";
						goto IL_0d2a;
					}
					if ((long)obj == 3037181223L && entryId == "main.wait")
					{
						bool flag7 = BlockedByState(gameState2, "main.wait");
						object obj2 = 0;
						string text2 = "main.wait";
						commandExecutor = null;
						if (!flag7)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433310");
							CommandExecutor commandExecutor2 = default;
							bool flag8 = (object)commandExecutor2 == null;
							object obj3 = 0;
							CommandExecutor commandExecutor3 = null;
							if (!flag8)
							{
								commandExecutor2.TryRunFellatioCompanionRound("main.wait");
								obj3 = 0;
								commandExecutor3 = commandExecutor2;
							}
							if (!gameState2.isAfterOrgasm && !gameState2.dildoAttached && !gameState2.vibeAttached)
							{
								float num = (float)gameState2.arousal * 5f;
								float num2 = num / 6f;
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180405B20");
								object obj4 = default;
								int delta = obj4 - gameState2.arousal;
								gameState2.ChangeArousal(delta);
								float num3 = gameState2.orgasm * 5f;
								float orgasm = num3 / 6f;
								gameState2.orgasm = orgasm;
							}
							string key;
							if (UnityEngine.Random.Range(0, 3) == 0)
							{
								key = "wait.tick";
							}
							else
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
								object arg = default;
								key = $"wait.tick.alt{arg}";
							}
							string text3 = LangManager.T(key);
							bool flag9 = text3.StartsWith("[");
							bool flag10 = !flag9;
							string text4 = text3;
							if (!flag10)
							{
								string text5 = LangManager.T("wait.tick");
								text4 = text5;
							}
							bool flag11 = text4.StartsWith("[");
							object obj5 = 0;
							int num4 = (int)"[";
							if (!flag11)
							{
								SystemLog.Log(text4, 1);
								obj5 = 0;
								num4 = 1;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E330");
							TurnManager turnManager = default;
							if ((object)turnManager != null)
							{
								int num5 = ReceptionInitializer.WaitSeconds(gameState2.totalTimeSeconds);
								turnManager.EndTurn(num5);
							}
							LockInput(4f);
							return;
						}
						goto IL_0d4e;
					}
				}
			}
			else if ((nint)obj > 1435502297)
			{
				if ((nint)obj == 1550257394)
				{
					if (entryId == "main.masturbate")
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433310");
						UnityEngine.Object obj6 = default;
						if (obj6 != null)
						{
							((CommandExecutor)obj6).TryRunFellatioCompanionRound("order.player_masturbate");
							((CommandExecutor)obj6).ExecuteMisc("order.player_masturbate");
						}
						LockInput();
						return;
					}
				}
				else if ((nint)obj == 1912448349)
				{
					text = "order.cancel";
					goto IL_0d2a;
				}
			}
			else if ((nint)obj == 980729970)
			{
				if (entryId == "outfit.cancel")
				{
					goto IL_09f3;
				}
			}
			else if ((nint)obj == 1435502297 && entryId == "main.quit")
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18041E330");
				TurnManager turnManager2 = default;
				turnManager2?.QuitGame();
				return;
			}
			goto IL_078e;
			IL_0215:
			ShowMenu(menu);
			return;
			IL_078e:
			if (!entryId.StartsWith("outfit."))
			{
				if (!entryId.StartsWith("order."))
				{
					if (!entryId.StartsWith("touch."))
					{
						bool flag12 = entryId != "ongoing.stop_boob";
						object obj7 = 0;
						string text6 = "ongoing.stop_boob";
						if (flag12)
						{
							bool flag13 = entryId != "ongoing.stop_pussy";
							obj7 = 0;
							text6 = "ongoing.stop_pussy";
							if (flag13)
							{
								bool flag14 = entryId != "ongoing.stop_nipple";
								obj7 = 0;
								text6 = "ongoing.stop_nipple";
								if (flag14)
								{
									if (entryId != "ongoing.stop")
									{
										MenuDefinition menuDefinition = CurrentMenu;
										if (CurrentMenu != null)
										{
											Predicate<MenuEntry> match = (Predicate<object>)((MenuEntry e) =>
											{
												//IL_0048: Expected I4, but got Obj
												if (e == null)
												{
													NullReferenceException ex = new NullReferenceException();
													return (byte)(int)ex != 0;
												}
												return e.id == entryId;
											});
											MenuEntry menuEntry = menuDefinition.entries.Find(match);
											if (menuEntry != null && menuEntry.costSeconds > 0)
											{
												((TurnManager)(object)((List<MenuEntry>)null).Find(match))?.EndTurn((float)menuEntry.costSeconds);
												goto IL_0bbd;
											}
										}
										goto IL_0bcd;
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433310");
									CommandExecutor commandExecutor4 = default;
									commandExecutor4?.StopOngoingCommand();
									goto IL_0bbd;
								}
							}
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433310");
						CommandExecutor commandExecutor5 = default;
						commandExecutor5?.StopMasturbationPart(entryId);
					}
					else
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433310");
						UnityEngine.Object obj8 = default;
						if (obj8 != null)
						{
							((CommandExecutor)obj8).TryRunFellatioCompanionRound(entryId);
							((CommandExecutor)obj8).ExecuteTouch(entryId);
						}
					}
				}
				else
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180433310");
					UnityEngine.Object obj9 = default;
					if (obj9 != null)
					{
						((CommandExecutor)obj9).TryRunFellatioCompanionRound(entryId);
						Reaction reaction = ((CommandExecutor)obj9).ExecuteOrder(entryId);
					}
				}
				goto IL_0bbd;
			}
			if ((object)CommandExecutor.Instance != null)
			{
				CommandExecutor.Instance.TryRunFellatioCompanionRound(entryId);
			}
			HandleOutfitChange(entryId);
			float num6 = inputLockUntil;
			float time = Time.time;
			float num7 = time + 3f;
			if (inputLockUntil < num7)
			{
				num6 = num7;
			}
			inputLockUntil = num6;
		}

		private void HandleOutfitChange(string entryId)
		{
			string[] array = entryId.Split('.');
			string text;
			if (array.Length >= 3)
			{
				string commandId = "outfit." + array[1];
				if (int.TryParse(array[2], out var result))
				{
					if (CommandExecutor.Instance != null)
					{
						Reaction reaction = CommandExecutor.Instance.ExecuteOutfit(commandId, (OutfitState)result);
						menuStack.Clear();
						MenuDefinition mainMenu = MenuRegistry.GetMainMenu();
						ShowMenu(mainMenu, pushToStack: false);
					}
					return;
				}
				text = "[CommandBox]target parsing fail from outfit ID: ";
			}
			else
			{
				text = "[CommandBox] wrong outfit ID: ";
			}
			string message = text + entryId;
			Debug.LogError(message);
		}

		private unsafe MenuDefinition BuildOutfitMenu()
		{
			//IL_03f5: Expected Obj, but got I4
			//IL_0421: Expected I4, but got Obj
			//IL_0043: Expected Obj, but got I4
			//IL_0468: Unknown result type (might be due to invalid IL or missing references)
			//IL_046d: Expected I4, but got Unknown
			//IL_00d2: Expected VT, but got Ref
			//IL_00f6: Expected Obj, but got I
			//IL_029c: Unknown result type (might be due to invalid IL or missing references)
			//IL_02a1: Expected I4, but got Unknown
			//IL_0303: Expected I4, but got Obj
			//IL_022c: Expected Obj, but got I
			//IL_0243: Expected I, but got Obj
			//IL_016b: Expected Obj, but got I
			//IL_01b0: Expected Obj, but got I
			GameStateManager gameStateManager = GameStateManager.Instance;
			MenuDefinition menuDefinition2;
			MenuDefinition menuDefinition3;
			DanaPose currentDanaPose;
			if ((object)GameStateManager.Instance != null)
			{
				GameState gameState = gameStateManager.State;
				MenuDefinition menuDefinition = new MenuDefinition("outfit");
				bool flag = gameStateManager.State == null;
				object obj = 0;
				menuDefinition2 = menuDefinition;
				menuDefinition3 = menuDefinition;
				if (!flag)
				{
					currentDanaPose = gameState.currentDanaPose;
					List<OutfitTransitionRules.Transition> possibleTransitions = OutfitTransitionRules.GetPossibleTransitions(gameState.currentDanaPose, gameState.currentOutfit);
					if (possibleTransitions != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
						nint num = 0;
						List<object>.Enumerator enumerator = default;
						object obj2 = default;
						object arg = default;
						while (enumerator.MoveNext())
						{
							bool flag2 = obj2 == null;
							List<object>.Enumerator enumerator2 = (List<object>.Enumerator)(&enumerator);
							if (!flag2)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ stack_-50+20]");
								string id = "outfit." + (string)0;
								CommandDefinition commandDefinition = CommandRegistry.Get(id);
								if (commandDefinition != null)
								{
									if (obj2 == null)
									{
										throw new NullReferenceException();
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ stack_-50+20]");
									string id2 = $"outfit.{0}.{arg}";
									if (menuDefinition == null)
									{
										throw new NullReferenceException();
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ stack_-50+18]");
									MenuEntry item = new MenuEntry(id2, (string)0, commandDefinition.costSeconds);
									if (menuDefinition.entries == null)
									{
										throw new NullReferenceException();
									}
									menuDefinition.entries.Add(item);
									num = 0;
								}
								else
								{
									if (obj2 == null)
									{
										throw new NullReferenceException();
									}
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v386 @ stack_-50+20]");
									string message = "[CommandBox] unregistered outfit command: outfit." + (string)0;
									Debug.LogWarning(message);
									num = unchecked((nint)null);
								}
								continue;
							}
							throw new NullReferenceException();
						}
						((List<OutfitTransitionRules.Transition>.Enumerator*)(&enumerator))->Dispose();
						bool flag3 = menuDefinition == null;
						currentDanaPose = (DanaPose)(int)(&enumerator);
						if (!flag3)
						{
							List<object> entries = (List<object>)(object)menuDefinition.entries;
							MenuEntry menuEntry = null;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
							menuEntry.id = "outfit.cancel";
							menuEntry.labelKey = "cmd.cancel";
							currentDanaPose = (DanaPose)(menuEntry + 24);
							menuEntry.costSeconds = 0;
							if (menuDefinition.entries != null)
							{
								int version = entries._version + 1;
								entries._version = version;
								currentDanaPose = (DanaPose)entries._items;
								int size = entries._size;
								if (entries._items != null)
								{
									int size2 = entries._size;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ rcx_v11 (Reception.Data.DanaPose)+18]");
									if ((nint)size2 >= (nint)0)
									{
										((List<object>)(object)menuDefinition.entries).AddWithResize((object)menuEntry);
										menuDefinition2 = menuDefinition;
									}
									else
									{
										int size3 = entries._size + 1;
										entries._size = size3;
										int size4 = entries._size;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ rcx_v11 (Reception.Data.DanaPose)+18]");
										if ((nint)size4 >= (nint)0)
										{
											return (MenuDefinition)(object)new IndexOutOfRangeException();
										}
										menuDefinition2 = menuDefinition;
									}
									goto IL_037a;
								}
							}
						}
					}
					goto IL_04b9;
				}
			}
			else
			{
				MenuDefinition menuDefinition4 = new MenuDefinition("outfit");
				object obj = 0;
				menuDefinition2 = menuDefinition4;
				menuDefinition3 = menuDefinition4;
			}
			bool flag4 = menuDefinition2 == null;
			currentDanaPose = (DanaPose)menuDefinition3;
			if (!flag4)
			{
				MenuEntry menuEntry2 = null;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
				menuEntry2.id = "outfit.cancel";
				menuEntry2.labelKey = "cmd.cancel";
				currentDanaPose = (DanaPose)(menuEntry2 + 24);
				menuEntry2.costSeconds = 0;
				if (menuDefinition2.entries != null)
				{
					menuDefinition2.entries.Add(menuEntry2);
					goto IL_037a;
				}
			}
			goto IL_04b9;
			IL_037a:
			return menuDefinition2;
			IL_04b9:
			throw new NullReferenceException();
		}

		private MenuDefinition BuildOrderMenu()
		{
			//IL_00a0: Expected I, but got Obj
			//IL_003a: Expected I, but got Obj
			GameStateManager gameStateManager = GameStateManager.Instance;
			MenuDefinition menuDefinition2;
			if ((object)GameStateManager.Instance != null)
			{
				MenuDefinition menuDefinition = new MenuDefinition("order");
				bool flag = gameStateManager.State == null;
				menuDefinition2 = menuDefinition;
				nint num = unchecked((nint)null);
				if (!flag)
				{
					List<MenuEntry> collection = OrderMenuBuilder.Build(gameStateManager.State);
					((List<object>)(object)menuDefinition.entries).AddRange((IEnumerable<object>)collection);
					menuDefinition2 = menuDefinition;
					num = 0;
				}
			}
			else
			{
				MenuDefinition menuDefinition3 = new MenuDefinition("order");
				menuDefinition2 = menuDefinition3;
				nint num = unchecked((nint)null);
			}
			List<object> entries = (List<object>)(object)menuDefinition2.entries;
			MenuEntry menuEntry = null;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			menuEntry.id = "order.cancel";
			menuEntry.labelKey = "cmd.cancel";
			menuEntry.costSeconds = 0;
			int version = entries._version + 1;
			entries._version = version;
			object[] items = entries._items;
			if (entries._size >= items.Length)
			{
				entries.AddWithResize((object)menuEntry);
			}
			else
			{
				int size = entries._size + 1;
				entries._size = size;
				if (entries._size >= items.Length)
				{
					return (MenuDefinition)(object)new IndexOutOfRangeException();
				}
				int num2 = default;
				items[num2] = menuEntry;
			}
			return menuDefinition2;
		}

		private MenuDefinition BuildTouchMenu()
		{
			//IL_00a0: Expected I, but got Obj
			//IL_003a: Expected I, but got Obj
			GameStateManager gameStateManager = GameStateManager.Instance;
			MenuDefinition menuDefinition2;
			if ((object)GameStateManager.Instance != null)
			{
				MenuDefinition menuDefinition = new MenuDefinition("touch");
				bool flag = gameStateManager.State == null;
				menuDefinition2 = menuDefinition;
				nint num = unchecked((nint)null);
				if (!flag)
				{
					List<MenuEntry> collection = TouchMenuBuilder.Build(gameStateManager.State);
					((List<object>)(object)menuDefinition.entries).AddRange((IEnumerable<object>)collection);
					menuDefinition2 = menuDefinition;
					num = 0;
				}
			}
			else
			{
				MenuDefinition menuDefinition3 = new MenuDefinition("touch");
				menuDefinition2 = menuDefinition3;
				nint num = unchecked((nint)null);
			}
			List<object> entries = (List<object>)(object)menuDefinition2.entries;
			MenuEntry menuEntry = null;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
			menuEntry.id = "touch.cancel";
			menuEntry.labelKey = "cmd.cancel";
			menuEntry.costSeconds = 0;
			int version = entries._version + 1;
			entries._version = version;
			object[] items = entries._items;
			if (entries._size >= items.Length)
			{
				entries.AddWithResize((object)menuEntry);
			}
			else
			{
				int size = entries._size + 1;
				entries._size = size;
				if (entries._size >= items.Length)
				{
					return (MenuDefinition)(object)new IndexOutOfRangeException();
				}
				int num2 = default;
				items[num2] = menuEntry;
			}
			return menuDefinition2;
		}

		public CommandBox()
		{
			List<CommandButton> list = new List<CommandButton>();
			activeButtons = list;
			menuStack = new Stack<MenuDefinition>();
			inputLockUntil = -1f;
		}
	}
}

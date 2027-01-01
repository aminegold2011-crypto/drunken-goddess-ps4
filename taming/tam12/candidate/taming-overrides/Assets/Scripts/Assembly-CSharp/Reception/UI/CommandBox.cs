using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Reception.Controllers;
using Reception.Data;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace Reception.UI
{
	// Reconstructed from recovered Assembly-CSharp IL (CommandBox).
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
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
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
					_003C_003E4__this.ApplySelection();
				}
				return false;
			}

			bool IEnumerator.MoveNext()
			{
				return MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				throw new NotSupportedException();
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
				if (inputLockUntil > Time.time)
				{
					return true;
				}
				if (SystemLog.Instance != null)
				{
					return SystemLog.Instance.pendingLogs != null && SystemLog.Instance.pendingLogs.Count > 0;
				}
				return false;
			}
		}

		public void LockInput(float seconds = -1f)
		{
			float num = inputLockUntil;
			float time = Time.time;
			float num2 = (3f < seconds) ? seconds : 3f;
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
				buttonTemplate.SetActive(false);
			}
		}

		private void Start()
		{
			ShowMenu(MenuRegistry.GetMainMenu(), false);
		}

		private void Update()
		{
			CheckOngoingState();
			GameState state = null;
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null)
			{
				state = manager.State;
				if (state != null && state.isOrgasming)
				{
					if (Input.anyKeyDown && SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayBack();
					}
					return;
				}
			}
			ChoiceUI choiceUI = ChoiceUI.Instance;
			if (choiceUI != null && choiceUI.isActive)
			{
				if (Input.anyKeyDown && !Input.GetKeyDown(KeyCode.LeftArrow) && !Input.GetKeyDown(KeyCode.RightArrow) && !Input.GetKeyDown(KeyCode.Return) && !Input.GetKeyDown(KeyCode.KeypadEnter) && !Input.GetKeyDown(KeyCode.Z))
				{
					if (SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayBack();
					}
				}
				return;
			}
			if (state.isBlowjobInProgress)
			{
				if (Input.anyKeyDown && SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayBack();
				}
				return;
			}
			PlayerActionSequencer sequencer = PlayerActionSequencer.Instance;
			if (sequencer != null && sequencer.IsBusy)
			{
				if (Input.GetKeyDown(KeyCode.UpArrow) || Input.GetKeyDown(KeyCode.DownArrow) || Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter) || Input.GetKeyDown(KeyCode.Z) || Input.GetKeyDown(KeyCode.X) || Input.GetKeyDown(KeyCode.Escape) || Input.GetMouseButtonDown(1))
				{
					if (SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayBack();
					}
				}
				return;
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
			if (Input.GetKeyDown(KeyCode.UpArrow) || Input.GetKeyDown(KeyCode.DownArrow) || Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter) || Input.GetKeyDown(KeyCode.Z) || Input.GetKeyDown(KeyCode.X) || Input.GetKeyDown(KeyCode.Escape) || Input.GetMouseButtonDown(1))
			{
				if (SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayBack();
				}
			}
		}

		private void CheckOngoingState()
		{
			ChoiceUI choiceUI = ChoiceUI.Instance;
			if (choiceUI != null && choiceUI.isActive)
			{
				return;
			}
			GameStateManager manager = GameStateManager.Instance;
			if (manager == null)
			{
				return;
			}
			GameState state = manager.State;
			if (state == null || state.currentMasturbation > MasturbationType.None || state.isAssShaking || state.isInSex)
			{
				return;
			}
			bool noOngoing = string.IsNullOrEmpty(state.ongoingCommandId);
			string menuId = CurrentMenu != null ? CurrentMenu.menuId : null;
			bool showingOngoing = menuId == "ongoing";
			if (!noOngoing && !showingOngoing)
			{
				menuStack.Clear();
				ShowMenu(MenuRegistry.GetOngoingMenu(), false);
			}
			else if (noOngoing && showingOngoing)
			{
				menuStack.Clear();
				ShowMenu(MenuRegistry.GetMainMenu(), false);
			}
		}

		public void ShowMenu(MenuDefinition menu, bool pushToStack = true)
		{
			if (menu == null)
			{
				return;
			}
			if (pushToStack && CurrentMenu != null)
			{
				menuStack.Push(CurrentMenu);
			}
			ClearButtons();
			CurrentMenu = menu;
			SelectedIndex = 0;
			for (int i = 0; i < menu.entries.Count; i++)
			{
				MenuEntry menuEntry = menu.entries[i];
				GameObject gameObject = UnityEngine.Object.Instantiate(buttonTemplate, buttonContainer);
				gameObject.SetActive(true);
				gameObject.name = "Btn_" + menuEntry.id;
				CommandButton component = gameObject.GetComponent<CommandButton>();
				if (component != null)
				{
					CommandDefinition definition = CommandRegistry.Get(menuEntry.id);
					bool isContinuous = definition != null && definition.isContinuous;
					component.SetData(menuEntry.labelKey, menuEntry.costSeconds, isContinuous);
					int capturedIndex = i;
					component.OnClick = delegate
					{
						OnButtonClicked(capturedIndex);
					};
					activeButtons.Add(component);
				}
			}
			StartCoroutine(ApplySelectionDeferred());
		}

		[IteratorStateMachine(typeof(_003CApplySelectionDeferred_003Ed__22))]
		private IEnumerator ApplySelectionDeferred()
		{
			_003CApplySelectionDeferred_003Ed__22 obj = new _003CApplySelectionDeferred_003Ed__22(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		public void GoBack()
		{
			if (menuStack.Count > 0)
			{
				if (SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayBack();
				}
				ShowMenu(menuStack.Pop(), false);
			}
		}

		private void ClearButtons()
		{
			foreach (CommandButton commandButton in activeButtons)
			{
				if (commandButton != null)
				{
					UnityEngine.Object.Destroy(commandButton.gameObject);
				}
			}
			activeButtons.Clear();
		}

		public void RefreshMainMenuIfShown()
		{
			if (CurrentMenu != null && CurrentMenu.menuId == "main")
			{
				ShowMenu(MenuRegistry.GetMainMenu(), false);
			}
		}

		private void HandleKeyboardInput()
		{
			if (activeButtons.Count == 0)
			{
				return;
			}
			if (Input.GetKeyDown(KeyCode.UpArrow))
			{
				if (activeButtons.Count != 0)
				{
					SelectedIndex = (SelectedIndex - 1 + activeButtons.Count) % activeButtons.Count;
					ApplySelection();
					if (SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayCursor();
					}
				}
			}
			else if (Input.GetKeyDown(KeyCode.DownArrow))
			{
				MoveSelection(1);
			}
			else if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter) || Input.GetKeyDown(KeyCode.Z))
			{
				if (SelectedIndex >= 0 && SelectedIndex < activeButtons.Count)
				{
					OnButtonClicked(SelectedIndex);
				}
			}
			else if (Input.GetKeyDown(KeyCode.Escape) || Input.GetKeyDown(KeyCode.X))
			{
				GoBack();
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
			if (activeButtons.Count != 0)
			{
				SelectedIndex = (SelectedIndex + activeButtons.Count + delta) % activeButtons.Count;
				ApplySelection();
				if (SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayCursor();
				}
			}
		}

		private void ConfirmSelection()
		{
			if (SelectedIndex >= 0 && SelectedIndex < activeButtons.Count)
			{
				OnButtonClicked(SelectedIndex);
			}
		}

		private void ApplySelection()
		{
			for (int i = 0; i < activeButtons.Count; i++)
			{
				CommandButton commandButton = activeButtons[i];
				bool selected = i == SelectedIndex;
				commandButton.hasAppliedOnce = true;
				bool instant = !commandButton.hasAppliedOnce;
				if (commandButton.isSelected != selected || !commandButton.hasAppliedOnce)
				{
					commandButton.isSelected = selected;
					commandButton.ApplyVisual(selected, instant);
				}
			}
			if (scrollRect != null && SelectedIndex >= 0 && SelectedIndex < activeButtons.Count)
			{
				ScrollToButton(activeButtons[SelectedIndex]);
			}
		}

		private void ScrollToButton(CommandButton btn)
		{
			if (btn == null || scrollRect == null)
			{
				return;
			}
			RectTransform component = btn.GetComponent<RectTransform>();
			Vector2 anchoredPosition = component.anchoredPosition;
			float buttonTop = 0f - anchoredPosition.y;
			Rect rect = component.rect;
			Rect viewportRect = scrollRect.viewport.rect;
			Rect contentRect = scrollRect.content.rect;
			if (!(viewportRect.height < contentRect.height))
			{
				return;
			}
			float scrollable = contentRect.height - viewportRect.height;
			float scrollTop = (1f - scrollRect.verticalNormalizedPosition) * scrollable;
			float buttonBottom = rect.height + buttonTop;
			if (!(scrollTop > buttonTop))
			{
				if (buttonBottom > scrollTop + viewportRect.height)
				{
					scrollRect.verticalNormalizedPosition = 1f - (buttonBottom - viewportRect.height) / scrollable;
				}
			}
			else
			{
				scrollRect.verticalNormalizedPosition = 1f - buttonTop / scrollable;
			}
		}

		private void OnButtonClicked(int index)
		{
			if (index < 0)
			{
				return;
			}
			if (index >= activeButtons.Count || CurrentMenu == null)
			{
				return;
			}
			if (index >= CurrentMenu.entries.Count)
			{
				return;
			}
			if (PlayerActionSequencer.Instance != null && PlayerActionSequencer.Instance.IsBusy)
			{
				if (SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayBack();
				}
				return;
			}
			if (IsInputLocked)
			{
				if (SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayBack();
				}
				return;
			}
			if (ChoiceUI.Instance != null && ChoiceUI.Instance.isActive)
			{
				if (SfxManager.Instance != null)
				{
					SfxManager.Instance.PlayBack();
				}
				return;
			}
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null)
			{
				GameState state = manager.State;
				if (state != null && (state.isBlowjobInProgress || state.isOrgasming))
				{
					if (SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayBack();
					}
					return;
				}
			}
			if (SelectedIndex != index)
			{
				SelectedIndex = index;
				ApplySelection();
			}
			if (SfxManager.Instance != null)
			{
				SfxManager.Instance.PlayConfirm();
			}
			HandleEntryClick(CurrentMenu.entries[index].id);
		}

		private static bool BlockedByState(GameState state, string entryId)
		{
			if (state != null && state.isAfterOrgasm)
			{
				if (entryId == "main.wait")
				{
					return false;
				}
				if (!state.isInSex || entryId != "main.touch")
				{
					return true;
				}
			}
			return false;
		}

		private void HandleEntryClick(string entryId)
		{
			PlayerActionSequencer sequencer = PlayerActionSequencer.Instance;
			if (sequencer != null && sequencer.IsBusy)
			{
				return;
			}
			GameState state = null;
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null)
			{
				state = manager.State;
				if (state != null && (state.isBlowjobInProgress || state.isOrgasming) && entryId != "main.masturbate")
				{
					if (SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayBack();
					}
					return;
				}
			}
			Debug.Log("[CommandBox] click: " + entryId);
			switch (entryId)
			{
			case "main.outfit":
				if (BlockedByState(state, "main.outfit"))
				{
					if (SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayBack();
					}
					return;
				}
				ShowMenu(BuildOutfitMenu());
				return;
			case "main.touch":
				if (BlockedByState(state, "main.touch"))
				{
					if (SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayBack();
					}
					return;
				}
				ShowMenu(BuildTouchMenu());
				return;
			case "main.order":
				ShowMenu(BuildOrderMenu());
				return;
			case "touch.cancel":
			case "order.cancel":
			case "outfit.cancel":
				GoBack();
				return;
			case "main.wait":
				if (BlockedByState(state, "main.wait"))
				{
					if (SfxManager.Instance != null)
					{
						SfxManager.Instance.PlayBack();
					}
					return;
				}
				{
					CommandExecutor commandExecutor = CommandExecutor.Instance;
					if (commandExecutor != null)
					{
						commandExecutor.TryRunFellatioCompanionRound("main.wait");
					}
					if (!state.isAfterOrgasm && !state.dildoAttached && !state.vibeAttached)
					{
						int delta = Mathf.RoundToInt((float)state.arousal * 5f / 6f) - state.arousal;
						state.ChangeArousal(delta);
						state.orgasm = state.orgasm * 5f / 6f;
					}
					int num = UnityEngine.Random.Range(0, 3);
					string key = (num == 0) ? "wait.tick" : $"wait.tick.alt{num}";
					string text = LangManager.T(key);
					if (text.StartsWith("["))
					{
						text = LangManager.T("wait.tick");
					}
					if (!text.StartsWith("["))
					{
						SystemLog.Log(text, 1);
					}
					if (TurnManager.Instance != null)
					{
						TurnManager.Instance.EndTurn(ReceptionInitializer.WaitSeconds(state.totalTimeSeconds));
					}
					LockInput(4f);
					return;
				}
			case "main.masturbate":
				{
					CommandExecutor commandExecutor = CommandExecutor.Instance;
					if (commandExecutor != null)
					{
						commandExecutor.TryRunFellatioCompanionRound("order.player_masturbate");
						commandExecutor.ExecuteMisc("order.player_masturbate");
					}
					LockInput();
					return;
				}
			case "main.quit":
				if (TurnManager.Instance != null)
				{
					TurnManager.Instance.QuitGame();
				}
				return;
			default:
				if (entryId.StartsWith("outfit."))
				{
					if (CommandExecutor.Instance != null)
					{
						CommandExecutor.Instance.TryRunFellatioCompanionRound(entryId);
					}
					HandleOutfitChange(entryId);
					LockInput();
					return;
				}
				if (entryId.StartsWith("order."))
				{
					CommandExecutor commandExecutor = CommandExecutor.Instance;
					if (commandExecutor != null)
					{
						commandExecutor.TryRunFellatioCompanionRound(entryId);
						commandExecutor.ExecuteOrder(entryId);
					}
					LockInput();
					menuStack.Clear();
					ShowMenu(MenuRegistry.GetMainMenu(), false);
					return;
				}
				if (entryId.StartsWith("touch."))
				{
					CommandExecutor commandExecutor = CommandExecutor.Instance;
					if (commandExecutor != null)
					{
						commandExecutor.TryRunFellatioCompanionRound(entryId);
						commandExecutor.ExecuteTouch(entryId);
					}
					LockInput();
					menuStack.Clear();
					ShowMenu(MenuRegistry.GetMainMenu(), false);
					return;
				}
				if (entryId == "ongoing.stop_boob" || entryId == "ongoing.stop_pussy" || entryId == "ongoing.stop_nipple")
				{
					CommandExecutor commandExecutor = CommandExecutor.Instance;
					if (commandExecutor != null)
					{
						commandExecutor.StopMasturbationPart(entryId);
					}
					LockInput();
					menuStack.Clear();
					ShowMenu(MenuRegistry.GetMainMenu(), false);
					return;
				}
				if (entryId == "ongoing.stop")
				{
					CommandExecutor commandExecutor = CommandExecutor.Instance;
					if (commandExecutor != null)
					{
						commandExecutor.StopOngoingCommand();
					}
					LockInput();
					menuStack.Clear();
					ShowMenu(MenuRegistry.GetMainMenu(), false);
					return;
				}
				{
					MenuEntry menuEntry = CurrentMenu != null ? CurrentMenu.entries.Find(x => x.id == entryId) : null;
					if (menuEntry != null && menuEntry.costSeconds > 0)
					{
						if (TurnManager.Instance != null)
						{
							TurnManager.Instance.EndTurn(menuEntry.costSeconds);
						}
						LockInput();
					}
					menuStack.Clear();
					ShowMenu(MenuRegistry.GetMainMenu(), false);
					return;
				}
			}
		}

		private void HandleOutfitChange(string entryId)
		{
			string[] array = entryId.Split('.');
			if (array.Length >= 3)
			{
				string commandId = "outfit." + array[1];
				if (int.TryParse(array[2], out int result))
				{
					if (CommandExecutor.Instance != null)
					{
						CommandExecutor.Instance.ExecuteOutfit(commandId, (OutfitState)result);
						menuStack.Clear();
						ShowMenu(MenuRegistry.GetMainMenu(), false);
					}
					return;
				}
				Debug.LogError("[CommandBox]target parsing fail from outfit ID: " + entryId);
			}
			else
			{
				Debug.LogError("[CommandBox] wrong outfit ID: " + entryId);
			}
		}

		private MenuDefinition BuildOutfitMenu()
		{
			MenuDefinition menu = new MenuDefinition("outfit");
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null)
			{
				GameState state = manager.State;
				if (state != null)
				{
					List<OutfitTransitionRules.Transition> possibleTransitions = OutfitTransitionRules.GetPossibleTransitions(state.currentDanaPose, state.currentOutfit);
					if (possibleTransitions != null)
					{
						foreach (OutfitTransitionRules.Transition item in possibleTransitions)
						{
							string id = "outfit." + item.commandIdSuffix;
							CommandDefinition definition = CommandRegistry.Get(id);
							if (definition != null)
							{
								string entryId = $"outfit.{item.commandIdSuffix}.{(int)item.target}";
								menu.entries.Add(new MenuEntry(entryId, item.commandLabelKey, definition.costSeconds));
							}
							else
							{
								Debug.LogWarning("[CommandBox] unregistered outfit command: outfit." + item.commandIdSuffix);
							}
						}
					}
				}
			}
			menu.entries.Add(new MenuEntry("outfit.cancel", "cmd.cancel", 0));
			return menu;
		}

		private MenuDefinition BuildOrderMenu()
		{
			MenuDefinition menu = new MenuDefinition("order");
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null && manager.State != null)
			{
				menu.entries.AddRange(OrderMenuBuilder.Build(manager.State));
			}
			menu.entries.Add(new MenuEntry("order.cancel", "cmd.cancel", 0));
			return menu;
		}

		private MenuDefinition BuildTouchMenu()
		{
			MenuDefinition menu = new MenuDefinition("touch");
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null && manager.State != null)
			{
				menu.entries.AddRange(TouchMenuBuilder.Build(manager.State));
			}
			menu.entries.Add(new MenuEntry("touch.cancel", "cmd.cancel", 0));
			return menu;
		}

		public CommandBox()
		{
			activeButtons = new List<CommandButton>();
			menuStack = new Stack<MenuDefinition>();
			inputLockUntil = -1f;
		}
	}
}

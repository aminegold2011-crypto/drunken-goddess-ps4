using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.SceneManagement;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace LockerMiniGame
{
	public class ChangingRoomManager : MonoBehaviour
	{
		[Serializable]
		public class SitPose
		{
			public Image body;

			public Image blush;

			public Image eyebrow;

			[Tooltip("Eye 1, 2, 3 ... (index 0 = eye 1)")]
			public Image[] eyes;

			[Tooltip("Shut eyes, used for blinking")]
			public Image eyeClosed;

			[Tooltip("Mouth 1, 2, 3 (index 0 = mouth 1)")]
			public Image[] mouths;

			public SitPose()
			{
				Image[] array = new Image[5];
				eyes = array;
				Image[] array2 = new Image[3];
				mouths = array2;
			}
		}

		private struct Turn
		{
			public RoomPhase phase;

			public int step;
		}

		private enum State
		{
			Select = 0,
			Busy = 1,
			Warning = 2,
			Finished = 3
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass129_0
		{
			public int k;

			public ChangingRoomManager _003C_003E4__this;

			internal void _003CStart_003Eb__1()
			{
				ChangingRoomManager changingRoomManager = _003C_003E4__this;
				if (changingRoomManager._state == State.Select)
				{
					changingRoomManager._selected = k;
					changingRoomManager.Play(changingRoomManager.sfxSelect);
					changingRoomManager.UpdateSizeUI();
					changingRoomManager.RefreshAwarenessText();
				}
			}
		}

















		[Header("Turn timing (seconds)")]
		[Tooltip("How long a peek lasts, per phase: Approach, Prep, Undress, Naked, Dressing, Close")]
		public float[] peekSecondsByPhase = new float[6] { 7.5f, 7.5f, 7.5f, 7.5f, 7.5f, 7.5f };

		[Tooltip("Wait when the hole is left shut (0 %)")]
		public float closedTurnSeconds = 2f;

		[Tooltip("Knob turn time per 90-degree step")]
		public float knobStepTime = 0.25f;

		public float viewFadeTime = 0.25f;

		[Tooltip("Delay between log lines")]
		public float logLineInterval = 1.2f;

		[Header("Awareness change per hole size")]
		public int closedDelta = -30;

		public Vector2Int delta50 = new Vector2Int(15, 25);

		public Vector2Int delta70;

		public int delta100 = 60;

		[Tooltip("A peek reaching this value shows the warning")]
		public int warnAt = 100;

		[Tooltip("'Keep watching' adds this much awareness and one more peek time; refused if it would reach Warn At")]
		public int extendCost = 5;

		[Tooltip("Smallest hole size (0 none, 1 = 50 %, 2 = 70 %, 3 = 100 %) at which today's panty gets into the dex")]
		public int dexMinSize = 2;

		[Tooltip("Seconds per 1-point step of the rolling awareness number")]
		public float awarenessTickTime = 0.025f;

		[Header("Extra naked action (Arin-alone days)")]
		[Tooltip("Arin-alone naked look-around: seconds per direction")]
		public float lookTurnSeconds = 1.2f;

		public float extraEndHold = 2f;

		public float sitDelay = 1f;

		[Tooltip("Old single 'Sit' frame only (used when the chair poses below are not set up)")]
		public float sitHold = 4f;

		[Header("Sitting on the chair (2026-12-13, Arin-alone days, naked step 1)")]
		[Tooltip("Arin sits on the chair only when S or M is at least this much; below it she just looks around and stands")]
		public float sitMinSM = 15f;

		[Tooltip("Chair pose 1: face 1/1/1, after this many seconds the eye steps start")]
		public float sitFirstHold = 1.4f;

		[Tooltip("Chair pose 1: seconds per expression step (eye 2, eye 3, eye 4 + mouth 2)")]
		public float sitFaceStep = 1f;

		[Tooltip("Chair pose 2 ('keep watching'): seconds per expression step (eye 4 + mouth 3, eye 2, eye 3)")]
		public float sit2FaceStep = 1.5f;

		[Tooltip("Seconds between blinks (random in this range)")]
		public Vector2 blinkInterval = new Vector2(2.5f, 5f);

		[Tooltip("How long the eyes stay shut in a blink")]
		public float blinkTime;

		[Header("Scene flow")]
		[Tooltip("Scene loaded when the last turn ends (for now: back to the lobby, in front of the locker)")]
		public string returnScene;

		public float exitFadeTime;

		[Header("Test values (used only when the scene runs without the main game)")]
		public RoomPhase testStartPhase;

		[Range(1f, 12f)]
		public int testMonth;

		public bool testAloneDay;

		[Tooltip("Test run: S or M is 15+ (Arin sits on the chair on an alone day)")]
		public bool testSitSM;

		[Header("Sound (volumes follow PlayerPrefs BGM / SE)")]
		public AudioClip bgm;

		[Range(0f, 1f)]
		public float bgmVolumeScale;

		public AudioClip sfxSelect;

		public AudioClip sfxPeek;

		public AudioClip sfxKnob;

		public AudioClip sfxReturn;

		public AudioClip sfxWarning;

		public AudioClip sfxNewPanty;

		public AudioClip sfxAwarenessTick;

		public AudioClip sfxExtend;

		[Header("References - views")]
		public GameObject lockerView;

		public GameObject roomView;

		public GameObject uiRoot;

		public Image hole0;

		public Image hole50;

		public Image hole70;

		public RectTransform knob;

		public Image dark50;

		public Image dark70;

		public Image dark100;

		public Image fade;

		[Header("References - room")]
		public Image doorOpen;

		public Image[] people;

		[Tooltip("Season order: 0 spring, 1 summer, 2 autumn, 3 winter")]
		public Image[] approach;

		public Image prepBody;

		public Image[] prepClothes;

		public Image[] undressBody;

		[Tooltip("Index = variant * 4 + season")]
		public Image[] undressClothes;

		[Tooltip("Panty layers of 'undress 4'")]
		public Image[] panties;

		[Tooltip("Underwear shown with each undress pose (2026-12-13): 1 bra, 2 panty, 3 panty, 4 none (pose 4 uses Panties)")]
		public Image[] undressUnderwear;

		public Image nakedStand;

		public Image nakedLook1;

		public Image nakedLook2;

		public Image dressing;

		public Image closeLocker;

		public Image sit;

		[Tooltip("'Sitting on the chair 1' (PSD group 'sitting on the chair 1')")]
		public SitPose sit1;

		[Tooltip("'Sitting on the chair 2' (PSD group 'sitting on the chair 2'), shown while 'keep watching' extends the peek")]
		public SitPose sit2;

		[Header("References - UI")]
		public Text statusText;

		public Text awarenessText;

		public Button peekButton;

		public Button[] sizeButtons;

		public RectTransform sizeCursor;

		[Tooltip("Panty dex: one icon + one '?' per slot")]
		public Image[] dexIcons;

		public GameObject[] dexUnknown;

		[Tooltip("Icon per panty id (slot 0 = panty1 ...). Empty slots stay '?'")]
		public Sprite[] pantyIcons;

		[Tooltip("Shown during a normal peek: time-left gauge + 'keep watching' button")]
		public GameObject peekUI;

		public Image peekTimeFill;

		public Button extendButton;

		public Text extendLabel;

		[Tooltip("Awareness shown next to the time-left gauge while peeking")]
		public Text peekAwarenessText;

		[Tooltip("'Keep watching' button height: two lines, the action and its awareness cost (the scene's button is 70)")]
		public float extendButtonHeight;

		public GameObject logRoot;

		public Text[] logLines;

		public GameObject warningRoot;

		public Text warningTitle;

		public Text warningBody;

		public Button warningYes;

		public Button warningNo;

		[Header("References - quit (Tools > WRMY > Locker MiniGame - Set Up Changing Room Quit)")]
		[Tooltip("'Quit' button (top right, while choosing a hole size)")]
		public Button quitButton;

		[Tooltip("Confirm window: title, body, Yes = quit, No = keep going")]
		public GameObject quitRoot;

		public Text quitTitle;

		public Text quitBody;

		public Button quitYes;

		public Button quitNo;

		private static readonly int[] SizeSteps = new int[4] { 0, 1, 2, 3 };

		private readonly List<Turn> _turns;

		private int _turnIndex;

		private State _state;

		private int _awareness;

		private int _shownAwareness;

		private int _awarenessTarget;

		private float _tickTimer;

		private int[] _deltas;

		private int _selected;

		private bool _warningAnswered;

		private bool _freeCloseUsed;

		private int _peekSize;

		private float _peekLeft;

		private float _peekTotal;

		private int _season;

		private bool _aloneDay;

		private bool _smSit;

		private int _undressVariant;

		private int _pantyIndex;

		private AudioSource _sfx;

		private AudioSource _music;

		private Text _extendCost;

		private bool _extendHover;

		private int _sitPose;

		private int _sitEye;

		private int _sitMouth;

		private bool _sitBlush;

		private bool _blinkShut;

		private float _blinkTimer;

		public readonly List<string> EditorTimeline;

		private float _editorStart;

		private readonly List<int> _sessionFound;

		private int _pendingDexPunch;

		private Turn Current
		{
			get
			{
				return _turns[_turnIndex];
			}
		}

		private bool HasSitPoses
		{
			get
			{
				if (sit1 == null)
				{
					return false;
				}
				SitPose sitPose = sit1;
				return sitPose.body != null;
			}
		}

		public int EditorBlinkCount { get; private set; }

		public bool EditorSequenceDone { get; private set; }

		private void Start()
		{
			Cursor.lockState = CursorLockMode.None;
			Cursor.visible = true;
			Time.timeScale = 1f;
			SetupAudio();
			ReadGameData(out var startPhase, out var pantySeed);
			_undressVariant = UnityEngine.Random.Range(0, 4);
			List<int> list = new List<int>();
			for (int i = 0; i < panties.Length; i++)
			{
				if ((bool)panties[i])
				{
					list.Add(i);
				}
			}
			_pantyIndex = ((list.Count > 0) ? list[new System.Random(pantySeed).Next(list.Count)] : (-1));
			BuildTurns(startPhase);
			for (int k = 0; k < sizeButtons.Length; k++)
			{
				if ((bool)sizeButtons[k])
				{
					_003C_003Ec__DisplayClass129_0 obj = new _003C_003Ec__DisplayClass129_0();
					obj._003C_003E4__this = this;
					obj.k = k;
					sizeButtons[k].onClick.AddListener(new UnityAction(obj._003CStart_003Eb__1));
				}
			}
			if ((bool)peekButton)
			{
				peekButton.onClick.AddListener(Peek);
			}
			if ((bool)warningNo)
			{
				warningNo.onClick.AddListener(delegate
				{
					_warningAnswered = true;
				});
			}
			if ((bool)warningYes)
			{
				warningYes.interactable = false;
			}
			if ((bool)extendButton)
			{
				extendButton.onClick.AddListener(ExtendPeek);
			}
			if ((bool)peekUI)
			{
				peekUI.SetActive(value: false);
			}
			if ((bool)quitButton)
			{
				quitButton.onClick.AddListener(AskQuit);
				LockerUiFx.AddHover(quitButton, 1.08f);
			}
			if ((bool)quitYes)
			{
				quitYes.onClick.AddListener(QuitNow);
			}
			if ((bool)quitNo)
			{
				quitNo.onClick.AddListener(CloseQuit);
			}
			if ((bool)quitRoot)
			{
				quitRoot.SetActive(value: false);
			}
			Text[] array = new Text[8] { statusText, awarenessText, warningTitle, warningBody, extendLabel, peekAwarenessText, quitTitle, quitBody };
			for (int l = 0; l < array.Length; l++)
			{
				LockerTexts.ApplyFont(array[l]);
			}
			for (int m = 0; m < logLines.Length; m++)
			{
				LockerTexts.ApplyFont(logLines[m]);
			}
			SetUpExtendButton();
			Text[] array2 = new Text[5] { statusText, awarenessText, peekAwarenessText, extendLabel, _extendCost };
			for (int n = 0; n < array2.Length; n++)
			{
				FitOneLine.Add(array2[n], 14);
			}
			if ((bool)uiRoot)
			{
				string[] array3 = new string[2] { "DexTitle", "HoleSizeTitle" };
				for (int num = 0; num < array3.Length; num++)
				{
					Transform transform = uiRoot.transform.Find(array3[num]);
					if ((bool)transform)
					{
						FitOneLine.Add(transform.GetComponent<Text>(), 14);
					}
				}
			}
			if ((bool)warningRoot)
			{
				warningRoot.SetActive(value: false);
			}
			ShowLockerView();
			RefreshDex(-1);
			RefreshAwarenessText();
			SetFade(1f);
			StartCoroutine(FirstTurn());
		}

		private void ReadGameData(out RoomPhase startPhase, out int pantySeed)
		{
			// HYPOTHESIS: PlayerData field offsets were mapped from lifted native-offset notes; pantySeed = daysSinceArinArrived * 7919 + 17 and the DataManager-null test branch are inferred (medium confidence).
			if (DataManager.instance != null)
			{
				PlayerData nowPlayer = DataManager.instance.nowPlayer;
				startPhase = (nowPlayer.lockerClearStage > 5) ? RoomPhase.Approach : (RoomPhase)nowPlayer.lockerClearStage;
				_season = SeasonOf(nowPlayer.currentMonth);
				_aloneDay = LockerFlow.IsAloneDay(nowPlayer.currentDay);
				_smSit = nowPlayer.s >= sitMinSM || nowPlayer.m >= sitMinSM;
				pantySeed = nowPlayer.daysSinceArinArrived * 7919 + 17;
			}
			else
			{
				startPhase = testStartPhase;
				_season = SeasonOf(testMonth);
				_aloneDay = testAloneDay;
				_smSit = testSitSM;
				pantySeed = Environment.TickCount;
			}
		}

		private static int SeasonOf(int month)
		{
		    if (month - 3 > 2)
		    {
		        if (month - 6 > 2)
		        {
		            if (month < 9)
		            {
		                return 3;
		            }
		            return ((month != 11 && ((month < 0) == (month - 11 < 0))) ? 1 : 0) + 2;
		        }
		        return 1;
		    }
		    return 0;
		}

		private void BuildTurns(RoomPhase start)
		{
		    _turns.Clear();
		    if (start > RoomPhase.Close)
		    {
		        return;
		    }
		    for (RoomPhase phase = start; phase <= RoomPhase.Close; phase++)
		    {
		        int count;
		        if (phase == RoomPhase.Undress)
		        {
		            count = (int)phase;
		        }
		        else if (phase == RoomPhase.Naked)
		        {
		            count = (_aloneDay ? 1 : 0) + 1;
		        }
		        else
		        {
		            count = 1;
		        }
		        for (int step = 0; step < count; step++)
		        {
		            _turns.Add(new Turn { phase = phase, step = step });
		        }
		    }
		}

		private IEnumerator FirstTurn()
		{
			yield return FadeTo(0f, 0.4f);
			BeginTurn(0);
		}

		private void BeginTurn(int index)
		{
		    _turnIndex = index;
		    _selected = -1;
		    _freeCloseUsed = false;
		    if (_deltas == null)
		    {
		        _deltas = new int[4];
		    }
		    _deltas[0] = closedDelta;
		    // HYPOTHESIS: lifted IL loads an unmanaged Vector2Int component then adds 1; inclusive max Random.Range(x, y + 1) is inferred.
		    _deltas[1] = UnityEngine.Random.Range(delta50.x, delta50.y + 1);
		    _deltas[2] = UnityEngine.Random.Range(delta70.x, delta70.y + 1);
		    _deltas[3] = delta100;
		    if ((bool)statusText)
		    {
		        statusText.text = LockerTexts.Format("room.status.arin", new object[]
		        {
		            LockerTexts.Get("locker.stage" + ((int)_turns[_turnIndex].phase).ToString())
		        });
		    }
		    _awarenessTarget = _awareness;
		    _state = State.Select;
		    UpdateSizeUI();
		    RefreshAwarenessText();
		}

		public void SelectSize(int k)
		{
			if (_state == State.Select)
			{
				_selected = k;
				Play(sfxSelect);
				UpdateSizeUI();
				RefreshAwarenessText();
			}
		}

		public void Peek()
		{
			if (_state == State.Select && _selected >= 0)
			{
				StartCoroutine(PeekRoutine());
			}
		}

		private IEnumerator PeekRoutine()
		{
			// HYPOTHESIS: original <PeekRoutine>d__137::MoveNext IL body is a lost ~101-byte stub (state bound <=7); this yield flow is inferred from surviving fields, tooltips and state range.
			if (_state != State.Select || _selected < 0)
			{
				yield break;
			}
			_state = State.Busy;
			int size = _selected;
			_peekSize = size;
			UpdateSizeUI();
			int delta = (_deltas != null && size >= 0 && size < _deltas.Length) ? _deltas[size] : 0;
			_awareness = Mathf.Max(0, _awareness + delta);
			_awarenessTarget = _awareness;
			RefreshAwarenessText();
			if (size <= 0)
			{
				_freeCloseUsed = true;
				yield return ClosedTurn();
			}
			else
			{
				Play(sfxKnob);
				yield return OpenTurn(size);
				ShowRoomView(size);
				Play(sfxPeek);
				float t = 0f;
				while (t < 1f)
				{
					t += Time.deltaTime / Mathf.Max(0.01f, viewFadeTime);
					SetFade(1f - Mathf.Clamp01(t));
					yield return null;
				}
				SetFade(0f);
				Turn turn = Current;
				if (_aloneDay && turn.phase == RoomPhase.Naked && turn.step > 0)
				{
					float seconds = PeekSeconds(turn.phase);
					_peekTotal = seconds;
					_peekLeft = seconds;
					if ((bool)extendLabel)
					{
						extendLabel.text = LockerTexts.Get("room.button.more");
					}
					if ((bool)_extendCost)
					{
						_extendCost.text = LockerTexts.Format("room.button.more.cost", extendCost);
					}
					if ((bool)peekUI)
					{
						peekUI.SetActive(true);
					}
					Coroutine logs = StartCoroutine(PeekLogs(turn));
					yield return ExtraNakedAction(turn.step);
					while (_peekLeft > 0f)
					{
						TickPeek();
						yield return null;
					}
					StopCoroutine(logs);
					if ((bool)peekUI)
					{
						peekUI.SetActive(false);
					}
					RefreshAwarenessText();
				}
				else
				{
					yield return NormalPeek();
				}
				Play(sfxReturn);
				yield return FadeTo(1f, viewFadeTime);
				ShowLockerView();
				SetFade(1f);
				yield return FadeTo(0f, viewFadeTime);
			}
			if (_awareness >= warnAt)
			{
				yield return WarningRoutine();
			}
			if (_turnIndex + 1 < _turns.Count)
			{
				BeginTurn(_turnIndex + 1);
			}
			else
			{
				EditorSequenceDone = true;
				yield return EndGame();
			}
		}

		public void AskQuit()
		{
			if (_state == State.Select && quitRoot != null)
			{
				Play(sfxSelect);
				_state = State.Busy;
				if ((bool)quitTitle)
				{
					string text = LockerTexts.Get("locker.quit.title");
					quitTitle.text = text;
				}
				if ((bool)quitBody)
				{
					string text2 = LockerTexts.Get("room.quit.body");
					quitBody.text = text2;
				}
				quitRoot.SetActive(value: true);
			}
		}

		private void CloseQuit()
		{
			Play(sfxSelect);
			if ((bool)quitRoot)
			{
				quitRoot.SetActive(value: false);
			}
			_state = State.Select;
			UpdateSizeUI();
		}

		private void QuitNow()
		{
			if (_state != State.Finished)
			{
				Play(sfxSelect);
				if ((bool)quitRoot)
				{
					quitRoot.SetActive(value: false);
				}
				StopAllCoroutines();
				StartCoroutine(EndGame());
			}
		}

		private IEnumerator WarningRoutine()
		{
			_state = State.Warning;
			Play(sfxWarning);
			_warningAnswered = false;
			if ((bool)warningTitle)
			{
				warningTitle.text = LockerTexts.Get("room.warn.title");
			}
			if ((bool)warningBody)
			{
				warningBody.text = LockerTexts.Get("room.warn.body");
			}
			if ((bool)warningRoot)
			{
				warningRoot.SetActive(true);
			}
			while (!_warningAnswered)
			{
				yield return null;
			}
			if ((bool)warningRoot)
			{
				warningRoot.SetActive(false);
			}
			_state = State.Busy;
		}

		private IEnumerator RestInTurn()
		{
			ClearLog();
			int delta = 0;
			if (_deltas != null && _deltas.Length > 1)
			{
				delta = _deltas[1];
			}
			if (delta > 0)
			{
				AddLog(LockerTexts.Format("room.log.rest", delta.ToString("+0;-0;0")));
				yield return new WaitForSeconds(1.5f);
			}
			ClearLog();
		}

		private IEnumerator ClosedTurn()
		{
			SetUIVisible(false);
			ClearLog();
			AddLog(LockerTexts.Get("room.log.closed"));
			yield return new WaitForSeconds(closedTurnSeconds);
			ClearLog();
			SetUIVisible(true);
		}

		private IEnumerator OpenTurn(int size)
		{
			// HYPOTHESIS: original <OpenTurn>d__144::MoveNext body is a lost ~101-byte stub (state bound <=8); per-90-degree knob stepping and the EaseOut/SetHole/sfxKnob sequence are inferred.
			int step = 0;
			while (step < size)
			{
				float from = step * 90f;
				float to = (step + 1) * 90f;
				Play(sfxKnob);
				float t = 0f;
				while (t < 1f)
				{
					t += Time.deltaTime / Mathf.Max(0.01f, knobStepTime);
					SetKnob(Mathf.Lerp(from, to, EaseOut(t)));
					yield return null;
				}
				SetKnob(to);
				step++;
				SetHole(step);
				yield return null;
			}
		}

		private IEnumerator NormalPeek()
		{
			Turn current = Current;
			float seconds = PeekSeconds(current.phase);
			_peekTotal = seconds;
			_peekLeft = seconds;
			if ((bool)extendLabel)
			{
				extendLabel.text = LockerTexts.Get("room.button.more");
			}
			if ((bool)_extendCost)
			{
				_extendCost.text = LockerTexts.Format("room.button.more.cost", new object[1] { extendCost });
			}
			if ((bool)peekUI)
			{
				peekUI.SetActive(true);
			}
			Coroutine logs = StartCoroutine(PeekLogs(current));
			while (_peekLeft > 0f)
			{
				_peekLeft = Mathf.Max(0f, _peekLeft - Time.deltaTime);
				if ((bool)peekTimeFill)
				{
					peekTimeFill.fillAmount = Mathf.Clamp01(_peekLeft / Mathf.Max(0.01f, _peekTotal));
				}
				yield return null;
			}
			StopCoroutine(logs);
			if ((bool)peekUI)
			{
				peekUI.SetActive(false);
			}
			RefreshAwarenessText();
		}

		private void SetUpExtendButton()
		{
			// HYPOTHESIS: lifted IL zeroed/bogus Vector2 layout literals and stack values; the half-split offsets, pivot compensation and Mathf.RoundToInt are inferred (0.72f ratio and pointer lambdas are IL-backed).
			if (!extendButton || !extendLabel)
			{
				return;
			}
			RectTransform buttonRect = (RectTransform)extendButton.transform;
			float num = extendButtonHeight - buttonRect.rect.height;
			if (num > 0f)
			{
				Vector2 sizeDelta = buttonRect.sizeDelta;
				buttonRect.sizeDelta = new Vector2(sizeDelta.x, sizeDelta.y + num);
				Vector2 anchoredPosition = buttonRect.anchoredPosition;
				buttonRect.anchoredPosition = new Vector2(anchoredPosition.x, anchoredPosition.y + num * buttonRect.pivot.y);
			}
			RectTransform labelRect = extendLabel.rectTransform;
			labelRect.anchorMin = Vector2.zero;
			labelRect.anchorMax = Vector2.one;
			labelRect.offsetMin = Vector2.zero;
			labelRect.offsetMax = new Vector2(0f, extendButtonHeight * -0.5f);
			GameObject costObject = UnityEngine.Object.Instantiate(extendLabel.gameObject, extendLabel.transform.parent);
			_extendCost = costObject.GetComponent<Text>();
			_extendCost.name = "Cost";
			RectTransform costRect = _extendCost.rectTransform;
			costRect.anchorMin = Vector2.zero;
			costRect.anchorMax = Vector2.one;
			costRect.offsetMin = new Vector2(0f, extendButtonHeight * 0.5f);
			costRect.offsetMax = Vector2.zero;
			_extendCost.resizeTextForBestFit = false;
			int num2 = extendLabel.resizeTextForBestFit ? extendLabel.resizeTextMaxSize : extendLabel.fontSize;
			float num3 = (float)num2 * 0.72f;
			_extendCost.fontSize = Mathf.RoundToInt(num3);
			_extendCost.text = LockerTexts.Format("room.button.more.cost", extendCost);
			EventTrigger trigger = extendButton.gameObject.AddComponent<EventTrigger>();
			Action onEnter = delegate
			{
				_extendHover = true;
				RefreshAwarenessText();
			};
			Action onExit = delegate
			{
				_extendHover = false;
				RefreshAwarenessText();
			};
			AddTrigger(trigger, EventTriggerType.PointerEnter, onEnter);
			AddTrigger(trigger, EventTriggerType.PointerExit, onExit);
		}

		private static void AddTrigger(EventTrigger trigger, EventTriggerType type, Action action)
		{
			EventTrigger.Entry entry = new EventTrigger.Entry();
			entry.eventID = type;
			entry.callback.AddListener(delegate(BaseEventData _)
			{
				action();
			});
			trigger.triggers.Add(entry);
		}

		private IEnumerator PeekLogs(Turn turn)
		{
			AddLog(AwarenessLog());
			yield return new WaitForSeconds(logLineInterval);
			if (_peekLeft > 0f)
			{
				AddLog(LockerTexts.Get(SituationKey(turn.phase)));
				if (turn.phase == RoomPhase.Undress && _undressVariant == 3 && _pantyIndex >= 0 && _peekSize >= dexMinSize && DiscoverPanty())
				{
					yield return new WaitForSeconds(logLineInterval);
					if (_peekLeft > 0f)
					{
						Play(sfxNewPanty);
						AddLog(LockerTexts.Get("room.log.newpanty"));
					}
				}
			}
		}

		public void ExtendPeek()
		{
		    if (!(_peekLeft > 0f))
		    {
		        return;
		    }
		    if (_awareness + extendCost < warnAt)
		    {
		        _awareness += extendCost;
		        _awarenessTarget = _awareness;
		        float seconds = PeekSeconds(_turns[_turnIndex].phase);
		        _peekLeft += seconds;
		        _peekTotal = Mathf.Max(_peekTotal, _peekLeft);
		        Play(sfxExtend);
		    }
		    else
		    {
		        AddLog(LockerTexts.Get("room.log.toorisky"));
		    }
		}

		private IEnumerator ExtraNakedAction(int step)
		{
			// HYPOTHESIS: original <ExtraNakedAction>d__150::MoveNext body is a lost ~101-byte stub (state bound <=11); the hold sequence nakedStand -> nakedLook1 -> nakedLook2 -> extraEndHold/SitOnChair is inferred.
			float turn = Mathf.Max(0.05f, lookTurnSeconds);
			ShowOnly(nakedStand);
			yield return HoldPeek(turn);
			if (_peekLeft > 0f)
			{
				ShowOnly(nakedLook1);
				yield return HoldPeek(turn);
			}
			if (_peekLeft > 0f)
			{
				ShowOnly(nakedLook2);
				yield return HoldPeek(turn);
			}
			if (_peekLeft > 0f)
			{
				ShowOnly(nakedStand);
				if (step > 0 && _smSit && HasSitPoses)
				{
					yield return SitOnChair();
				}
				else
				{
					yield return HoldPeek(Mathf.Max(0.05f, extraEndHold));
				}
			}
			if (_sitPose != 0)
			{
				HideSit();
			}
		}

		private IEnumerator SitOnChair()
		{
			// HYPOTHESIS: original <SitOnChair>d__153::MoveNext body is a lost ~101-byte stub (state bound <=8); delay, pose-1/pose-2 frame steps and SitHintLog kickoff are inferred from SitPose tooltips and the eye/mouth arrays.
			float delay = Mathf.Max(0f, sitDelay);
			float t = 0f;
			while (t < delay)
			{
				t += Time.deltaTime;
				yield return null;
			}
			if (!HasSitPoses)
			{
				ShowOnly(sit);
				yield return HoldPeek(Mathf.Max(0.05f, sitHold));
				ShowOnly(nakedStand);
				yield break;
			}
			ShowSit(1, 1, 1, false);
			StartCoroutine(SitHintLog());
			yield return HoldPeek(Mathf.Max(0.05f, sitFirstHold));
			if (_peekLeft > 0f)
			{
				ShowSit(1, 2, 1, false);
				yield return HoldPeek(Mathf.Max(0.05f, sitFaceStep));
			}
			if (_peekLeft > 0f)
			{
				ShowSit(1, 3, 1, false);
				yield return HoldPeek(Mathf.Max(0.05f, sitFaceStep));
			}
			if (_peekLeft > 0f)
			{
				ShowSit(1, 4, 2, true);
				yield return HoldPeek(Mathf.Max(0.05f, sitFaceStep));
			}
			if (_peekLeft > 0f && sit2 != null && sit2.body != null)
			{
				ShowSit(2, 4, 3, true);
				yield return HoldPeek(Mathf.Max(0.05f, sit2FaceStep));
				if (_peekLeft > 0f)
				{
					ShowSit(2, 2, 3, true);
					yield return HoldPeek(Mathf.Max(0.05f, sit2FaceStep));
				}
				if (_peekLeft > 0f)
				{
					ShowSit(2, 3, 3, true);
					yield return HoldPeek(Mathf.Max(0.05f, sit2FaceStep));
				}
			}
			HideSit();
			ShowOnly(nakedStand);
		}

		private IEnumerator SitHintLog()
		{
			yield return new WaitForSeconds(logLineInterval);
			if (_sitPose != 0 && _peekLeft > 0f)
			{
				AddLog(LockerTexts.Get("room.log.sit.hint"));
			}
		}

		private IEnumerator HoldPeek(float seconds)
		{
			float t = 0f;
			while (seconds > t)
			{
				_peekLeft = Mathf.Max(0f, _peekLeft - Time.deltaTime);
				if ((bool)peekTimeFill)
				{
					peekTimeFill.fillAmount = Mathf.Clamp01(_peekLeft / Mathf.Max(0.01f, _peekTotal));
				}
				yield return null;
				t += Time.deltaTime;
			}
		}

		private void TickPeek()
		{
			float deltaTime = Time.deltaTime;
			float num = _peekLeft - deltaTime;
			bool flag = !(0f < num);
			float peekLeft = 0f;
			if (!flag)
			{
				peekLeft = num;
			}
			_peekLeft = peekLeft;
			if (!peekTimeFill)
			{
				return;
			}
			bool flag2 = !(0.01f < _peekTotal);
			float num2 = 0.01f;
			if (!flag2)
			{
				num2 = _peekTotal;
			}
			float num3 = _peekLeft / num2;
			if (!(0f > num3))
			{
				if (num3 > 1f)
				{
					num3 = 1f;
				}
			}
			else
			{
				num3 = 0f;
			}
			peekTimeFill.fillAmount = num3;
		}

		private void ShowSit(int pose, int eye, int mouth, bool blush)
		{
		    if (_sitPose == 0)
		    {
		        Image[] array = new Image[4] { nakedStand, nakedLook1, nakedLook2, sit };
		        for (int i = 0; i < array.Length; i++)
		        {
		            if ((bool)array[i])
		            {
		                array[i].gameObject.SetActive(false);
		            }
		        }
		        _blinkShut = false;
		        _blinkTimer = UnityEngine.Random.Range(blinkInterval.x, blinkInterval.y);
		    }
		    _sitBlush = blush;
		    _sitPose = pose;
		    _sitEye = eye;
		    _sitMouth = mouth;
		    ApplySitFace();
		}

		private void HideSit()
		{
			_sitPose = 0;
			_blinkShut = false;
			ApplySitFace();
		}

		private void ApplySitFace()
		{
		    for (int pose = 1; pose <= 2; pose++)
		    {
		        SitPose sitPose = (pose == 1) ? sit1 : sit2;
		        if (sitPose == null)
		        {
		            continue;
		        }
		        SetActive(sitPose.body, _sitPose == pose);
		        SetActive(sitPose.blush, _sitPose == pose && _sitBlush);
		        SetActive(sitPose.eyebrow, _sitPose == pose);
		        SetActive(sitPose.eyeClosed, _sitPose == pose && _blinkShut);
		        if (sitPose.eyes != null)
		        {
		            for (int i = 0; i < sitPose.eyes.Length; i++)
		            {
		                SetActive(sitPose.eyes[i], _sitPose == pose && !_blinkShut && _sitEye - 1 == i);
		            }
		        }
		        if (sitPose.mouths != null)
		        {
		            for (int i = 0; i < sitPose.mouths.Length; i++)
		            {
		                SetActive(sitPose.mouths[i], _sitPose == pose && _sitMouth - 1 == i);
		            }
		        }
		    }
		}

		private void UpdateBlink()
		{
		    if (_sitPose == 0)
		    {
		        return;
		    }
		    float dt = Time.deltaTime;
		    _blinkTimer -= dt;
		    if (_blinkTimer > 0f)
		    {
		        return;
		    }
		    _blinkShut = !_blinkShut;
		    _blinkTimer = _blinkShut ? blinkTime : UnityEngine.Random.Range(blinkInterval.x, blinkInterval.y);
		    ApplySitFace();
		    if (_blinkShut)
		    {
		        EditorBlinkCount++;
		    }
		}

		[Conditional("UNITY_EDITOR")]
		private void EditorNote(string what)
		{
		    if (EditorTimeline.Count > 300)
		    {
		        EditorTimeline.RemoveAt(0);
		    }
		    EditorTimeline.Add(Time.time.ToString("0.00").PadLeft(6) + " s   " + what);
		}

		private IEnumerator EndGame()
		{
			_state = State.Finished;
			float musicStart = (bool)_music ? _music.volume : 0f;
			float t = 0f;
			while (t < 1f)
			{
				SetFade(t);
				if ((bool)_music)
				{
					_music.volume = (1f - t) * musicStart;
				}
				yield return null;
				t += Time.deltaTime / Mathf.Max(0.01f, exitFadeTime);
			}
			SetFade(1f);
			Debug.Log($"[ChangingRoom] Finished. Awareness {_awareness}.");
			if (DataManager.instance != null && DataManager.instance.nowPlayer != null)
			{
				DataManager.instance.nowPlayer.lockerRoomDoneDay = DataManager.instance.nowPlayer.daysSinceArinArrived;
			}
			LockerFlow.Pending = LockerReturn.Done;
			SceneManager.LoadScene(returnScene);
		}

		private void Update()
		{
		    if (_sitPose != 0)
		    {
		        float dt = Time.deltaTime;
		        if (!((_blinkTimer -= dt) > 0f))
		        {
		            _blinkShut = !_blinkShut;
		            _blinkTimer = _blinkShut ? blinkTime : UnityEngine.Random.Range(blinkInterval.x, blinkInterval.y);
		            ApplySitFace();
		            if (_blinkShut)
		            {
		                EditorBlinkCount++;
		            }
		        }
		    }
		    if (_shownAwareness != _awarenessTarget)
		    {
		        _tickTimer += Time.deltaTime;
		        if (_tickTimer >= awarenessTickTime)
		        {
		            while (_shownAwareness != _awarenessTarget && _tickTimer >= awarenessTickTime)
		            {
		                _tickTimer -= awarenessTickTime;
		                _shownAwareness += ((_shownAwareness < _awarenessTarget) ? 1 : -1);
		                if ((bool)sfxAwarenessTick && (bool)_sfx)
		                {
		                    _sfx.PlayOneShot(sfxAwarenessTick, 0.5f);
		                }
		            }
		        }
		        RefreshAwarenessText();
		    }
		    else
		    {
		        _tickTimer = 0f;
		    }
		}

		private void RefreshAwarenessText()
		{
		    string text = LockerTexts.Format("room.status.awareness", _shownAwareness);
		    if ((bool)awarenessText)
		    {
		        if (_state == State.Select && _selected >= 0 && _deltas != null && _selected < _deltas.Length)
		        {
		            text = LockerTexts.Format("room.status.awareness.preview", _shownAwareness, _deltas[_selected].ToString("+0;-0;+0"));
		        }
		        awarenessText.text = text;
		    }
		    if ((bool)peekAwarenessText)
		    {
		        if (_extendHover && (bool)peekUI && peekUI.activeInHierarchy && _peekLeft > 0f)
		        {
		            peekAwarenessText.text = LockerTexts.Format("room.status.awareness.preview", _shownAwareness, extendCost.ToString("+0;-0;+0"));
		        }
		        else
		        {
		            peekAwarenessText.text = text;
		        }
		    }
		}

		private string AwarenessLog()
		{
		    if (_awareness > 40)
		    {
		        return LockerTexts.Get(_awareness > 74 ? "room.log.aware3" : "room.log.aware2");
		    }
		    return LockerTexts.Get("room.log.aware1");
		}

		private bool DiscoverPanty()
		{
		    int item = _pantyIndex + 1;
		    List<int> list = ((DataManager.instance != null) ? DataManager.instance.nowPlayer.lockerPantiesFound : _sessionFound);
		    if (list == null)
		    {
		        list = _sessionFound;
		    }
		    if (!list.Contains(item))
		    {
		        list.Add(item);
		        _pendingDexPunch = _pantyIndex;
		        RefreshDex(-1);
		        return true;
		    }
		    return false;
		}

		private void RefreshDex(int highlight)
		{
		    List<int> list = ((DataManager.instance != null) ? DataManager.instance.nowPlayer.lockerPantiesFound : _sessionFound);
		    for (int i = 0; i < dexIcons.Length; i++)
		    {
		        bool found = list != null && list.Contains(i + 1) && i < pantyIcons.Length && pantyIcons[i] != null;
		        if ((bool)dexIcons[i])
		        {
		            dexIcons[i].sprite = (found ? pantyIcons[i] : null);
		            dexIcons[i].enabled = found;
		            if (i == highlight)
		            {
		                StartCoroutine(Punch(dexIcons[i].transform));
		            }
		        }
		        if (i < dexUnknown.Length && (bool)dexUnknown[i])
		        {
		            dexUnknown[i].SetActive(!found);
		        }
		    }
		}

		private void ShowLockerView()
		{
			if ((bool)roomView)
			{
				roomView.SetActive(value: false);
			}
			if ((bool)lockerView)
			{
				lockerView.SetActive(value: true);
			}
			SetHole(0);
			SetKnob(0f);
			ClearLog();
			SetUIVisible(on: true);
			if (_pendingDexPunch >= 0)
			{
				RefreshDex(_pendingDexPunch);
				_pendingDexPunch = -1;
			}
		}

		private void ShowRoomView(int size)
		{
			if ((bool)lockerView)
			{
				lockerView.SetActive(value: false);
			}
			if ((bool)roomView)
			{
				roomView.SetActive(value: true);
			}
			if ((bool)dark50)
			{
				dark50.gameObject.SetActive(size == 1);
			}
			if ((bool)dark70)
			{
				dark70.gameObject.SetActive(size == 2);
			}
			if ((bool)dark100)
			{
				dark100.gameObject.SetActive(size == 3);
			}
			Turn turn = _turns[_turnIndex];
			if ((bool)doorOpen)
			{
				doorOpen.gameObject.SetActive(turn.phase != RoomPhase.Approach);
			}
			if (people != null)
			{
				for (int i = 0; i < people.Length; i++)
				{
					if ((bool)people[i])
					{
						people[i].gameObject.SetActive(false);
					}
				}
			}
			List<int> list = new List<int>();
			if (people != null)
			{
				for (int j = 0; j < people.Length; j++)
				{
					if ((bool)people[j])
					{
						list.Add(j);
					}
				}
			}
			if (!_aloneDay && list.Count > 0)
			{
				int num = UnityEngine.Random.Range(1, Mathf.Min(3, list.Count) + 1);
				for (int k = 0; k < num && list.Count > 0; k++)
				{
					int index = UnityEngine.Random.Range(0, list.Count);
					int num2 = list[index];
					if ((bool)people[num2])
					{
						people[num2].gameObject.SetActive(true);
					}
					list.RemoveAt(index);
				}
			}
			HideArin();
			// HYPOTHESIS: the original switch (turn.phase) was lowered to an unresolved indirect jump in lifted IL; the case bodies mapped from the image arrays are inferred.
			switch (turn.phase)
			{
			case RoomPhase.Approach:
				SetActive(Pick(approach, _season), true);
				break;
			case RoomPhase.Prep:
				SetActive(prepBody, true);
				SetActive(Pick(prepClothes, _season), true);
				break;
			case RoomPhase.Undress:
			{
				int pose = Mathf.Clamp(turn.step, 0, 3);
				SetActive(Pick(undressBody, pose), true);
				SetActive(Pick(undressUnderwear, pose), true);
				SetActive(Pick(undressClothes, _undressVariant * 4 + _season), pose < 3);
				if (pose == 3)
				{
					SetActive(Pick(panties, _pantyIndex), true);
				}
				break;
			}
			case RoomPhase.Naked:
				ShowOnly(nakedStand);
				break;
			case RoomPhase.Dressing:
				SetActive(dressing, true);
				break;
			case RoomPhase.Close:
				SetActive(closeLocker, true);
				break;
			}
		}

		private void HideArin()
		{
			if (approach != null)
			{
				for (int i = 0; i < approach.Length; i++)
				{
					if ((bool)approach[i])
					{
						approach[i].gameObject.SetActive(false);
					}
				}
			}
			if ((bool)prepBody)
			{
				prepBody.gameObject.SetActive(false);
			}
			if (prepClothes != null)
			{
				for (int j = 0; j < prepClothes.Length; j++)
				{
					if ((bool)prepClothes[j])
					{
						prepClothes[j].gameObject.SetActive(false);
					}
				}
			}
			if (undressBody != null)
			{
				for (int k = 0; k < undressBody.Length; k++)
				{
					if ((bool)undressBody[k])
					{
						undressBody[k].gameObject.SetActive(false);
					}
				}
			}
			if (undressClothes != null)
			{
				for (int l = 0; l < undressClothes.Length; l++)
				{
					if ((bool)undressClothes[l])
					{
						undressClothes[l].gameObject.SetActive(false);
					}
				}
			}
			if (panties != null)
			{
				for (int m = 0; m < panties.Length; m++)
				{
					if ((bool)panties[m])
					{
						panties[m].gameObject.SetActive(false);
					}
				}
			}
			if (undressUnderwear != null)
			{
				for (int n = 0; n < undressUnderwear.Length; n++)
				{
					if ((bool)undressUnderwear[n])
					{
						undressUnderwear[n].gameObject.SetActive(false);
					}
				}
			}
			Image[] array = new Image[6] { nakedStand, nakedLook1, nakedLook2, dressing, closeLocker, sit };
			for (int num = 0; num < array.Length; num++)
			{
				if ((bool)array[num])
				{
					array[num].gameObject.SetActive(false);
				}
			}
			_sitPose = 0;
			_blinkShut = false;
			ApplySitFace();
		}

		private void ShowOnly(Image frame)
		{
			Image[] array = new Image[4] { nakedStand, nakedLook1, nakedLook2, sit };
			for (int i = 0; i < array.Length; i++)
			{
				if ((bool)array[i])
				{
					array[i].gameObject.SetActive(array[i] == frame);
				}
			}
			_sitPose = 0;
			_blinkShut = false;
			ApplySitFace();
		}

		private void SetHole(int step)
		{
		    if ((bool)hole0)
		    {
		        hole0.gameObject.SetActive(step == 0);
		    }
		    if ((bool)hole50)
		    {
		        hole50.gameObject.SetActive(step == 1);
		    }
		    if ((bool)hole70)
		    {
		        hole70.gameObject.SetActive(step == 2);
		    }
		}

		private void SetKnob(float degrees)
		{
		    if ((bool)knob)
		    {
		        knob.localRotation = Quaternion.Euler(0f, 0f, degrees);
		    }
		}

		private void SetUIVisible(bool on)
		{
			if ((bool)uiRoot)
			{
				uiRoot.SetActive(on);
			}
		}

		private void UpdateSizeUI()
		{
			if ((bool)peekButton)
			{
				peekButton.interactable = _state == State.Select && _selected >= 0;
				Text componentInChildren = peekButton.GetComponentInChildren<Text>(includeInactive: true);
				if ((bool)componentInChildren)
				{
					componentInChildren.text = LockerTexts.Get((_selected != 0) ? "room.button.peek" : "room.button.wait");
				}
			}
			if ((bool)sizeCursor)
			{
				bool flag = _selected >= 0 && _selected < sizeButtons.Length && (bool)sizeButtons[_selected];
				sizeCursor.gameObject.SetActive(flag);
				if (flag)
				{
					RectTransform rectTransform = sizeButtons[_selected].transform as RectTransform;
					if (rectTransform != null)
					{
						Rect rect = rectTransform.rect;
						Vector3 vector = rectTransform.TransformPoint(new Vector3(rect.center.x, rect.center.y, 0f));
						Vector3 position = sizeCursor.position;
						sizeCursor.position = new Vector3(vector.x, vector.y, position.z);
					}
				}
			}
			for (int i = 0; i < sizeButtons.Length; i++)
			{
				if ((bool)sizeButtons[i])
				{
					Text componentInChildren2 = sizeButtons[i].GetComponentInChildren<Text>();
					if ((bool)componentInChildren2)
					{
					// HYPOTHESIS: lifted IL lost the Text Color literals; selected Color.white and unselected alpha 0.6 are inferred.
						componentInChildren2.color = (i == _selected) ? Color.white : new Color(1f, 1f, 1f, 0.6f);
					}
				}
			}
		}

		private void ClearLog()
		{
		    Text[] array = logLines;
		    for (int i = 0; i < array.Length; i++)
		    {
		        if ((bool)array[i])
		        {
		            array[i].text = "";
		        }
		    }
		    if ((bool)logRoot)
		    {
		        logRoot.SetActive(false);
		    }
		}

		private void AddLog(string line)
		{
		    if ((bool)logRoot)
		    {
		        logRoot.SetActive(true);
		    }
		    for (int i = 0; i < logLines.Length - 1; i++)
		    {
		        if ((bool)logLines[i] && (bool)logLines[i + 1])
		        {
		            logLines[i].text = logLines[i + 1].text;
		        }
		    }
		    Text last = (logLines.Length > 0) ? logLines[logLines.Length - 1] : null;
		    if ((bool)last)
		    {
		        last.text = line;
		        StartCoroutine(FadeInText(last));
		    }
		}

		private IEnumerator FadeInText(Text t)
		{
			if (t == null)
			{
				yield break;
			}
			Color c = t.color;
			float k = 0f;
			while (k < 1f)
			{
				k += Time.deltaTime * 4f;
				Color color = c;
				color.a = c.a * Mathf.Clamp01(k);
				t.color = color;
				yield return null;
			}
			Color end = c;
			end.a = 1f;
			t.color = end;
		}

		private float PeekSeconds(RoomPhase p)
		{
			if (peekSecondsByPhase != null)
			{
				float[] array = peekSecondsByPhase;
				if ((int)p < array.Length)
				{
					return array[(int)p];
				}
			}
			return 5f;
		}

		private static string PhaseName(RoomPhase p)
		{
		    return LockerTexts.Get("locker.stage" + ((int)p).ToString());
		}

		private static string SituationKey(RoomPhase p)
		{
		    switch (p)
		    {
		    case RoomPhase.Approach:
		        return "room.log.approach";
		    case RoomPhase.Prep:
		        return "room.log.prep";
		    case RoomPhase.Undress:
		        return "room.log.undress";
		    case RoomPhase.Naked:
		        return "room.log.naked";
		    case RoomPhase.Dressing:
		        return "room.log.dressing";
		    default:
		        return "room.log.close";
		    }
		}

		private void SetupAudio()
		{
		    _sfx = base.gameObject.AddComponent<AudioSource>();
		    _sfx.playOnAwake = false;
		    _sfx.volume = PlayerPrefs.GetFloat("SE", 0.5f);
		    _music = base.gameObject.AddComponent<AudioSource>();
		    _music.playOnAwake = false;
		    _music.loop = true;
		    _music.volume = PlayerPrefs.GetFloat("BGM", 0.5f) * bgmVolumeScale;
		    if ((bool)bgm)
		    {
		        _music.clip = bgm;
		        _music.Play();
		    }
		}

		private void Play(AudioClip clip)
		{
			if ((bool)clip && (bool)_sfx)
			{
				_sfx.PlayOneShot(clip);
			}
		}

		private IEnumerator FadeTo(float target, float time)
		{
			if (fade == null)
			{
				yield break;
			}
			float start = fade.color.a;
			float t = 0f;
			while (t < 1f)
			{
				t += Time.deltaTime / Mathf.Max(0.01f, time);
				float k = Mathf.Clamp01(t);
				SetFade(start + (target - start) * k);
				yield return null;
			}
			SetFade(target);
		}

		private void SetFade(float a)
		{
		    if ((bool)fade)
		    {
		        Color color = fade.color;
		        color.a = a;
		        fade.color = color;
		        fade.raycastTarget = a > 0.01f;
		    }
		}

		private IEnumerator Punch(Transform tr)
		{
			float t = 0f;
			while (t < 1f)
			{
				float e = 1f - (1f - Mathf.Clamp01(t)) * (1f - Mathf.Clamp01(t));
				float s = 1f + 0.12f * Mathf.Clamp01(e);
				if ((object)tr != null)
				{
					tr.localScale = new Vector3(s, s, s);
				}
				yield return null;
				t += Time.deltaTime / 0.4f;
			}
			if ((object)tr != null)
			{
				tr.localScale = Vector3.one;
			}
		}

		private static Image Pick(Image[] list, int i)
		{
		    if (list == null || i < 0 || i >= list.Length)
		    {
		        return null;
		    }
		    return list[i];
		}

		private static void SetActive(Image img, bool on)
		{
			if ((bool)img)
			{
				GameObject gameObject = img.gameObject;
				gameObject.SetActive(on);
			}
		}

		private static float EaseOut(float t)
		{
		    float x = Mathf.Clamp01(t);
		    return 1f - (1f - x) * (1f - x);
		}

		public ChangingRoomManager()
		{
			// HYPOTHESIS: lifted IL ctor keeps only the first Vector2Int components (15, 40); second components 25/50 (delta50 field initializer, delta70 here) are inferred; blinkInterval (2.5f,5f) is IL-backed.
			blinkTime = 0.12f;
			delta70 = new Vector2Int(40, 50);
			returnScene = "Scenes/Lobby";
			exitFadeTime = 0.6f;
			testMonth = 6;
			testSitSM = true;
			bgmVolumeScale = 1f;
			people = new Image[3];
			approach = new Image[4];
			prepClothes = new Image[4];
			undressBody = new Image[4];
			undressClothes = new Image[16];
			panties = new Image[3];
			undressUnderwear = new Image[4];
			sit1 = new SitPose();
			sit2 = new SitPose();
			sizeButtons = new Button[4];
			dexIcons = new Image[10];
			dexUnknown = new GameObject[10];
			pantyIcons = new Sprite[10];
			extendButtonHeight = 104f;
			logLines = new Text[3];
			_turns = new List<Turn>();
			_turnIndex = -1;
			_state = State.Busy;
			_deltas = new int[4];
			_selected = -1;
			_sitEye = 1;
			_sitMouth = 1;
			EditorTimeline = new List<string>();
			_sessionFound = new List<int>();
			_pendingDexPunch = -1;
		}
	}
}

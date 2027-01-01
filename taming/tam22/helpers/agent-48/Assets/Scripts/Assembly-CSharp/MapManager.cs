using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;
using WRMY.Lobby;

// Reconstructed from the recovered Assembly-CSharp.dll
// (sha256 7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9,
// Cpp2IL-lifted IL plus ILSpy 11.3.0.10298 decompilation):
//   nested state machine <MoveCoroutine>d__74: .ctor 0x1b6ab0, Dispose 0x26f2,
//     MoveNext 0x1b6ad0, IEnumerator<object>.get_Current 0x1b7894,
//     IEnumerator.Reset 0x1b78a8, IEnumerator.get_Current 0x1b78f8;
//   get_WL 0x1ce04, get_ML 0x1ceac, add_Arrived 0x1cf54, remove_Arrived 0x1d024,
//   Start 0x1d0f4, MoveTo 0x1d320, MoveToPosition 0x1d580, MoveCoroutine 0x1d62c,
//   GetBGMByPosition 0x1d694, IsPlayingBGM 0x1d9ac, SyncBGM 0x1dbfc,
//   GetCanvasGroupByPosition 0x1dc70, SetCanvasGroupAlpha 0x1dee0,
//   SetLobbyForAfterMSG 0x1dfc0, EnterNightMode 0x1dfe0,
//   RefreshAfterMassageButtons 0x1e018, SetLobbyForClosed 0x1e15c,
//   SetMapExpansion 0x1e23c, OnLaundryBasketClicked 0x1e63c,
//   UpdateBasketTowelVisuals 0x1e65c, .ctor 0x1ecac,
//   <EnterNightMode>b__81_0 0x1ed08.
//
// HYPOTHESIS: the Cpp2IL lift drops struct/field loads and replaces them with
// uninitialized locals or placeholder notes. The affected expressions below
// are reconstructed from the surviving IL instructions, serialized field
// names/headers, recovered static array bytes and sibling code:
//   - get_WL/get_ML: the lifted getter loads an uninitialized Vector2 local in
//     both the shopLevel >= 3 and shopLevel < 3 paths (surviving test is
//     `shopLevel < 3` / `>= 3`). Both constants are lost; they are returned as
//     default(Vector2) here instead of inventing coordinates.
//   - Field defaults: the lifted .ctor stores moveDuration = 2f, lobby from
//     `ldc.i4 0` (Vector2 zero), hall from the 8-byte immediate 0xC4228000
//     plus a popped 0xC3868000 (-650f, -269f), and landryRoom from
//     0xC3290000 plus a popped 0xC3DF8000 (-169f, -447f). Restored as
//     Vector2 field initializers; lobby = (0, 0) is HYPOTHESIS for the lost
//     second component.
//   - GetBGMByPosition/GetCanvasGroupByPosition: the lifted IL inlines
//     Vector2 equality as `(a - b).x^2 + (a - b).y^2 < 9.9999994E-11f`
//     (Unity Vector2 ==), so the source comparisons are written with `==`.
//     GetBGMByPosition checks landryRoom first (returns 1 when shopState == 2,
//     otherwise 4), then lobby/hall/ML/WL (returns 1 when shopState == 2,
//     otherwise 2), else -1.
//   - Start: the Vector2 argument for GetBGMByPosition was lost; the lift
//     emits a placeholder for the load at MapManager+0x7C (lobby), so lobby
//     is passed here (HYPOTHESIS).
//   - SyncBGM and the EnterNightMode lambda: the Vector2 argument for
//     GetBGMByPosition is an uninitialized local; currentTarget is passed
//     (HYPOTHESIS; lobby would be the only other position plausible in these
//     two call sites).
//   - <MoveCoroutine>d__74.MoveNext: lost values are the GetBGMByPosition
//     destination argument (toPosition), the two GetCanvasGroupByPosition
//     arguments (fromPosition and toPosition), the bgBlackImage.color.a
//     initial alpha pair, the Vector2.Lerp expression assigned to
//     mapRectTransform.anchoredPosition, the Mathf.Lerp alpha assignment on
//     the Color copy, the final anchoredPosition/alpha snap (endPosition /
//     endAlpha), and the Arrived event argument (toPosition). The IL shows
//     Mathf.Clamp01 inlined around every use of `t`, and Vector2.operator==
//     inlined as the squared-distance epsilon test for isFromLobby/isToLobby.
//   - UpdateBasketTowelVisuals: the two pattern int[] tables were read from
//     the PE image via their field RVAs (0x2100: 1,0,2,0,1,2,0,1,2;
//     0x2218: 1,0,1,0,1,0). The counts array length load is lost; baskets.Length
//     is used (values are 0..2 and every pattern index is < baskets.Length).
//     The lifted call 0x1803EDE40 converts the float `q * 3f` to int; the
//     reachable float values are exactly 0f and 3f (q = 0 or 1), so
//     Mathf.RoundToInt is used (HYPOTHESIS: any rounding helper yields 0 or 3).
//   - .ctor keeps the lifted call to the empty Dispose() (no-op) and the
//     assignment of _003C_003E1__state from the state argument. The nested
//     field is private in metadata; the redundant outer-class state store
//     (already done by the constructor) is omitted so the source compiles.
//   - IEnumerator.Reset throws NotSupportedException; the lifted markers
//     around its object construction and every Cpp2IL/.ctor null-exception
//     artifact block are omitted.
public class MapManager : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CMoveCoroutine_003Ed__74 : IEnumerator<object>, IEnumerator, IDisposable
	{
		private int _003C_003E1__state;

		private object _003C_003E2__current;

		public MapManager _003C_003E4__this;

		public Vector2 toPosition;

		public Vector2 fromPosition;

		private int _003CtoBGM_003E5__2;

		private bool _003CchangeBGM_003E5__3;

		private Vector2 _003CstartPosition_003E5__4;

		private Vector2 _003CendPosition_003E5__5;

		private bool _003CisFromLobby_003E5__6;

		private bool _003CisToLobby_003E5__7;

		private float _003CstartAlpha_003E5__8;

		private float _003CendAlpha_003E5__9;

		private CanvasGroup _003CfromCanvasGroup_003E5__10;

		private CanvasGroup _003CtoCanvasGroup_003E5__11;

		private float _003CelapsedTime_003E5__12;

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
		public _003CMoveCoroutine_003Ed__74(int _003C_003E1__state)
		{
			// The lifted constructor invokes the empty Dispose(); kept for IL parity.
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			MapManager mapManager = _003C_003E4__this;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				mapManager.blockingImage.SetActive(true);
				// HYPOTHESIS: destination argument lost in the lift; toPosition is
				// the movement target stored in this state machine.
				int num = (_003CtoBGM_003E5__2 = mapManager.GetBGMByPosition(toPosition));
				_003CchangeBGM_003E5__3 = num >= 0 && !mapManager.IsPlayingBGM(num);
				if (_003CchangeBGM_003E5__3)
				{
					mapManager.soundManager.StopBGM();
				}
				mapManager.isMoving = true;
				_003CstartPosition_003E5__4 = mapManager.mapRectTransform.anchoredPosition;
				_003CendPosition_003E5__5 = toPosition;
				_003CisFromLobby_003E5__6 = fromPosition == mapManager.lobby;
				_003CisToLobby_003E5__7 = toPosition == mapManager.lobby;
				_003CstartAlpha_003E5__8 = 0f;
				if (_003CisFromLobby_003E5__6 && !_003CisToLobby_003E5__7)
				{
					_003CendAlpha_003E5__9 = 1f;
				}
				else if (_003CisToLobby_003E5__7 && !_003CisFromLobby_003E5__6)
				{
					_003CstartAlpha_003E5__8 = 1f;
					_003CendAlpha_003E5__9 = 0f;
				}
				else if (mapManager.bgBlackImage != null)
				{
					// HYPOTHESIS: the two lost float loads are the alpha of the
					// current background fade color (start and end).
					Color color = mapManager.bgBlackImage.color;
					_003CstartAlpha_003E5__8 = color.a;
					_003CendAlpha_003E5__9 = color.a;
				}
				else
				{
					_003CstartAlpha_003E5__8 = 0f;
					_003CendAlpha_003E5__9 = 0f;
				}
				// HYPOTHESIS: both GetCanvasGroupByPosition arguments were lost;
				// fromPosition and toPosition are the two endpoint positions.
				_003CfromCanvasGroup_003E5__10 = mapManager.GetCanvasGroupByPosition(fromPosition);
				_003CtoCanvasGroup_003E5__11 = mapManager.GetCanvasGroupByPosition(toPosition);
				_003CelapsedTime_003E5__12 = 0f;
			}
			else if (_003C_003E1__state != 1)
			{
				return false;
			}
			else
			{
				_003C_003E1__state = -1;
			}
			while (mapManager.moveDuration > _003CelapsedTime_003E5__12)
			{
				_003CelapsedTime_003E5__12 += Time.deltaTime;
				// HYPOTHESIS: the lift dropped the clamped write-back; each use
				// below is wrapped in Mathf.Clamp01 exactly as the IL clamps show.
				float t = _003CelapsedTime_003E5__12 / mapManager.moveDuration;
				// HYPOTHESIS: the Vector2.Lerp expression was lost into an
				// uninitialized local; standard linear interpolation is assumed.
				mapManager.mapRectTransform.anchoredPosition = Vector2.Lerp(_003CstartPosition_003E5__4, _003CendPosition_003E5__5, Mathf.Clamp01(t));
				if (mapManager.bgBlackImage != null)
				{
					// HYPOTHESIS: the Color alpha store was lost; the two
					// survivors are the Color get/set pair and the Clamp01 test.
					Color color2 = mapManager.bgBlackImage.color;
					color2.a = Mathf.Lerp(_003CstartAlpha_003E5__8, _003CendAlpha_003E5__9, Mathf.Clamp01(t));
					mapManager.bgBlackImage.color = color2;
				}
				if (_003CfromCanvasGroup_003E5__10 != null && _003CtoCanvasGroup_003E5__11 != null && _003CfromCanvasGroup_003E5__10 != _003CtoCanvasGroup_003E5__11)
				{
					mapManager.SetCanvasGroupAlpha(_003CfromCanvasGroup_003E5__10, 1f - Mathf.Clamp01(t));
					mapManager.SetCanvasGroupAlpha(_003CtoCanvasGroup_003E5__11, Mathf.Clamp01(t + t));
					if (_003CisFromLobby_003E5__6)
					{
						if (!_003CisToLobby_003E5__7)
						{
							mapManager.SetCanvasGroupAlpha(mapManager.iconCanvasGroup, 1f - Mathf.Clamp01(t));
							mapManager.SetCanvasGroupAlpha(mapManager.gaugeBarCanvasGroup, 1f - Mathf.Clamp01(t));
						}
					}
					else if (_003CisToLobby_003E5__7)
					{
						mapManager.SetCanvasGroupAlpha(mapManager.iconCanvasGroup, Mathf.Clamp01(t + t));
						mapManager.SetCanvasGroupAlpha(mapManager.gaugeBarCanvasGroup, Mathf.Clamp01(t + t));
					}
				}
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			// HYPOTHESIS: the final snap loads were lost; endPosition and
			// endAlpha are the only surviving endpoint values in the locals.
			mapManager.mapRectTransform.anchoredPosition = _003CendPosition_003E5__5;
			if (mapManager.bgBlackImage != null)
			{
				Color color3 = mapManager.bgBlackImage.color;
				color3.a = _003CendAlpha_003E5__9;
				mapManager.bgBlackImage.color = color3;
			}
			mapManager.isMoving = false;
			mapManager.blockingImage.SetActive(false);
			if (_003CchangeBGM_003E5__3)
			{
				mapManager.soundManager.PlayBGM(_003CtoBGM_003E5__2);
			}
			Action onMoveComplete = mapManager.OnMoveComplete;
			mapManager.OnMoveComplete = null;
			if (onMoveComplete != null)
			{
				onMoveComplete();
			}
			// HYPOTHESIS: the Arrived argument was lost; toPosition is passed.
			Action<Vector2> arrived = mapManager.Arrived;
			if (arrived != null)
			{
				arrived(toPosition);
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

	[Header("Map Settings")]
	public RectTransform mapRectTransform;

	public Image bgBlackImage;

	public float moveDuration = 2f;

	[Header("Map Objects")]
	public CanvasGroup lobbyCanvasGroup;

	public CanvasGroup hallCanvasGroup;

	public CanvasGroup landryRoomCanvasGroup;

	public CanvasGroup iconCanvasGroup;

	public CanvasGroup gaugeBarCanvasGroup;

	public CanvasGroup WLCanvasGroup;

	public CanvasGroup MLCanvasGroup;

	public GameObject blockingImage;

	[Header("Map Positions")]
	public Vector2 lobby = new Vector2(0f, 0f); // HYPOTHESIS: .ctor loaded only zero; y component lost

	public Vector2 hall = new Vector2(-650f, -269f); // recovered from .ctor immediates 0xC4228000 / 0xC3868000

	public Vector2 landryRoom = new Vector2(-169f, -447f); // recovered from .ctor immediates 0xC3290000 / 0xC3DF8000

	[Header("Touchable Objects")]
	public Image bgImage;

	public GameObject lampOn;

	public GameObject arrow_msgRoom;

	public GameObject night;

	public GameObject mirror;

	public GameObject mirror_night;

	public GameObject WLLockerlamp12;

	public GameObject WLLockerlamp34;

	public GameObject MLLockerlamp12;

	public GameObject MLLockerlamp34;

	public GameObject danaSD;

	[Header("After Massage Buttons")]
	public GameObject goHomeButton;

	public GameObject maintainButton;

	[Header("Map Expansion Related")]
	public GameObject arrow_ML12;

	public GameObject arrow_ML345;

	public GameObject goWL12;

	public GameObject goWL345;

	public GameObject WL12;

	public GameObject WL345;

	public GameObject ML12;

	public GameObject ML345;

	public Image BG_WL;

	public Image BG_ML;

	public Image hall_MLFloor;

	public Sprite BG_ML1;

	public Sprite BG_ML2;

	public Sprite BG_ML3;

	public Sprite BG_ML3_ST;

	public Sprite BG_ML45;

	public Sprite BG_ML45_ST;

	public Sprite BG_WL1;

	public Sprite BG_WL2;

	public Sprite BG_WL3;

	public Sprite BG_WL45;

	public Sprite hall_MLFloor1;

	public Sprite hall_MLFloor2;

	public Sprite hall_MLFloor3;

	[Header("Washing Machine Related")]
	public GameObject washingMachine_Content;

	public GameObject washingMachine_vibration;

	public GameObject basket1;

	public GameObject basket2;

	public GameObject basket3;

	[Header("Towel Box Related")]
	public GameObject towelStation_Towel1;

	public GameObject towelStation_Towel2;

	public GameObject towelStation_Towel3;

	[Header("Other Script References")]
	[SerializeField]
	private SoundManager soundManager;

	[SerializeField]
	private FadeInOut fadeInOut;

	public Action OnMoveComplete;

	public event Action<Vector2> Arrived;

	private bool isMoving;

	private Vector2 currentTarget;

	public Vector2 WL
	{
		get
		{
			// HYPOTHESIS: both shopLevel branches returned an uninitialized
			// Vector2 local in the lifted IL; both constants are lost and left
			// as default(Vector2).
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			if (nowPlayer.shopLevel >= 3)
			{
				return default(Vector2);
			}
			return default(Vector2);
		}
	}

	public Vector2 ML
	{
		get
		{
			// HYPOTHESIS: both shopLevel branches returned an uninitialized
			// Vector2 local in the lifted IL; both constants are lost and left
			// as default(Vector2).
			PlayerData nowPlayer = DataManager.instance.nowPlayer;
			if (nowPlayer.shopLevel >= 3)
			{
				return default(Vector2);
			}
			return default(Vector2);
		}
	}

	private void Start()
	{
		SetCanvasGroupAlpha(lobbyCanvasGroup, 1f);
		SetCanvasGroupAlpha(iconCanvasGroup, 1f);
		SetCanvasGroupAlpha(gaugeBarCanvasGroup, 1f);
		SetCanvasGroupAlpha(hallCanvasGroup, 0f);
		SetCanvasGroupAlpha(landryRoomCanvasGroup, 0f);
		SetCanvasGroupAlpha(MLCanvasGroup, 0f);
		SetCanvasGroupAlpha(WLCanvasGroup, 0f);
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		if (nowPlayer.shopState != 1)
		{
			PlayerData nowPlayer2 = DataManager.instance.nowPlayer;
			if (nowPlayer2.shopState == 2)
			{
				SetLobbyForClosed();
			}
		}
		else
		{
			arrow_msgRoom.SetActive(false);
		}
		RefreshAfterMassageButtons();
		currentTarget = lobby;
		// HYPOTHESIS: the lost GetBGMByPosition operand loads MapManager+0x7C
		// (lobby) in the lifted IL; lobby is passed here.
		int bGMByPosition = GetBGMByPosition(lobby);
		if (bGMByPosition >= 0 && !IsPlayingBGM(bGMByPosition))
		{
			soundManager.PlayBGM(bGMByPosition);
		}
		LobbyEasterEggs.SetLampLit(lampOn, true);
		LobbyEasterEggs.Attach(gameObject, lampOn, danaSD);
		SetMapExpansion();
	}

	public void MoveTo(string mapName)
	{
		Vector2 toPosition;
		switch (mapName.ToLower())
		{
		case "lobby":
			toPosition = lobby;
			break;
		case "hall":
			toPosition = hall;
			break;
		case "landryroom":
			toPosition = landryRoom;
			break;
		case "wl":
			toPosition = WL;
			break;
		case "ml":
			toPosition = ML;
			break;
		default:
			UnityEngine.Debug.LogWarning("Unknown map name: " + mapName);
			return;
		}
		if (!isMoving)
		{
			_003CMoveCoroutine_003Ed__74 obj = new _003CMoveCoroutine_003Ed__74(0);
			obj._003C_003E4__this = this;
			obj.fromPosition = currentTarget;
			obj.toPosition = toPosition;
			StartCoroutine(obj);
			currentTarget = toPosition;
		}
	}

	public void MoveToPosition(Vector2 targetPosition)
	{
		if (!isMoving)
		{
			_003CMoveCoroutine_003Ed__74 obj = new _003CMoveCoroutine_003Ed__74(0);
			obj._003C_003E4__this = this;
			obj.toPosition = targetPosition;
			obj.fromPosition = currentTarget;
			StartCoroutine(obj);
			currentTarget = targetPosition;
		}
	}

	[IteratorStateMachine(typeof(_003CMoveCoroutine_003Ed__74))]
	private IEnumerator MoveCoroutine(Vector2 fromPosition, Vector2 toPosition)
	{
		_003CMoveCoroutine_003Ed__74 obj = new _003CMoveCoroutine_003Ed__74(0);
		obj._003C_003E4__this = this;
		obj.fromPosition = fromPosition;
		obj.toPosition = toPosition;
		return obj;
	}

	private int GetBGMByPosition(Vector2 position)
	{
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		if (position == landryRoom)
		{
			return (nowPlayer.shopState == 2) ? 1 : 4;
		}
		if (position == lobby || position == hall || position == ML || position == WL)
		{
			return (nowPlayer.shopState == 2) ? 1 : 2;
		}
		return -1;
	}

	private bool IsPlayingBGM(int index)
	{
		if (soundManager != null && soundManager.BGM != null && soundManager.bgmClips != null && index >= 0 && index < soundManager.bgmClips.Length)
		{
			if (!soundManager.BGM.isPlaying)
			{
				return false;
			}
			return soundManager.BGM.clip == soundManager.bgmClips[index];
		}
		return true;
	}

	private void SyncBGM()
	{
		// HYPOTHESIS: the GetBGMByPosition argument is uninitialized in the
		// lift; currentTarget is the currently selected map position.
		int bGMByPosition = GetBGMByPosition(currentTarget);
		if (bGMByPosition >= 0 && !IsPlayingBGM(bGMByPosition))
		{
			soundManager.PlayBGM(bGMByPosition);
		}
	}

	private CanvasGroup GetCanvasGroupByPosition(Vector2 position)
	{
		if (position == lobby)
		{
			return lobbyCanvasGroup;
		}
		if (position == hall)
		{
			return hallCanvasGroup;
		}
		if (position == landryRoom)
		{
			return landryRoomCanvasGroup;
		}
		if (position == WL)
		{
			return WLCanvasGroup;
		}
		if (position == ML)
		{
			return MLCanvasGroup;
		}
		return null;
	}

	private void SetCanvasGroupAlpha(CanvasGroup canvasGroup, float alpha)
	{
		if (canvasGroup == null)
		{
			return;
		}
		canvasGroup.alpha = alpha;
		if (0f < alpha)
		{
			if (!canvasGroup.gameObject.activeInHierarchy)
			{
				canvasGroup.gameObject.SetActive(true);
			}
		}
		else
		{
			canvasGroup.gameObject.SetActive(false);
		}
	}

	private void SetLobbyForAfterMSG()
	{
		arrow_msgRoom.SetActive(false);
	}

	public void EnterNightMode()
	{
		Action onBlack = () =>
		{
			DataManager.instance.nowPlayer.shopState = 2;
			SetLobbyForClosed();
			RefreshAfterMassageButtons();
			// HYPOTHESIS: the GetBGMByPosition argument is uninitialized in the
			// lift; currentTarget is passed here.
			int bGMByPosition = GetBGMByPosition(currentTarget);
			if (bGMByPosition >= 0 && !IsPlayingBGM(bGMByPosition))
			{
				soundManager.PlayBGM(bGMByPosition);
			}
			if (ArinLobbyFlow.Instance != null)
			{
				ArinLobbyFlow.Instance.RefreshPlacement();
			}
			TimeSlotCard.Show();
		};
		fadeInOut.FadeThrough(onBlack);
	}

	private void RefreshAfterMassageButtons()
	{
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		if (goHomeButton != null)
		{
			goHomeButton.SetActive(nowPlayer.shopState == 1 || nowPlayer.shopState == 2);
		}
		if (maintainButton != null)
		{
			maintainButton.SetActive(nowPlayer.shopState == 1);
		}
	}

	private void SetLobbyForClosed()
	{
		arrow_msgRoom.SetActive(false);
		LobbyEasterEggs.SetLampLit(lampOn, true);
		mirror.SetActive(false);
		mirror_night.SetActive(true);
		night.SetActive(true);
		WLLockerlamp12.SetActive(true);
		WLLockerlamp34.SetActive(true);
		MLLockerlamp12.SetActive(true);
		MLLockerlamp34.SetActive(true);
		danaSD.SetActive(false);
	}

	private void SetMapExpansion()
	{
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		if (nowPlayer.shopLevel < 3)
		{
			arrow_ML12.SetActive(true);
			goWL12.SetActive(true);
			WL12.SetActive(true);
			ML12.SetActive(true);
			arrow_ML345.SetActive(false);
			goWL345.SetActive(false);
			WL345.SetActive(false);
			ML345.SetActive(false);
		}
		else
		{
			arrow_ML12.SetActive(false);
			goWL12.SetActive(false);
			WL12.SetActive(false);
			ML12.SetActive(false);
			arrow_ML345.SetActive(true);
			goWL345.SetActive(true);
			WL345.SetActive(true);
			ML345.SetActive(true);
		}
		if (nowPlayer.shopLevel == 1)
		{
			BG_ML.sprite = BG_ML1;
			BG_WL.sprite = BG_WL1;
			hall_MLFloor.sprite = hall_MLFloor1;
			return;
		}
		if (nowPlayer.shopLevel == 2)
		{
			BG_ML.sprite = BG_ML2;
			BG_WL.sprite = BG_WL2;
			hall_MLFloor.sprite = hall_MLFloor2;
			return;
		}
		if (nowPlayer.shopLevel == 3)
		{
			BG_ML.sprite = BG_ML3;
			BG_WL.sprite = BG_WL3;
			if (DataManager.instance.nowPlayer.seeThrough)
			{
				BG_ML.sprite = BG_ML3_ST;
			}
			hall_MLFloor.sprite = hall_MLFloor3;
			return;
		}
		if (nowPlayer.shopLevel < 4)
		{
			return;
		}
		BG_ML.sprite = BG_ML45;
		BG_WL.sprite = BG_WL45;
		if (DataManager.instance.nowPlayer.seeThrough)
		{
			BG_ML.sprite = BG_ML45_ST;
		}
		hall_MLFloor.sprite = hall_MLFloor3;
	}

	public void OnLaundryBasketClicked()
	{
		LaundryBasketTalk.Play(this);
	}

	public void UpdateBasketTowelVisuals()
	{
		GameObject[] baskets = ((basket3 != null) ? new GameObject[3] { basket1, basket2, basket3 } : new GameObject[2] { basket1, basket2 });
		// Verified against the PE image at the field RVAs:
		//   0x2100 (9 ints): 1, 0, 2, 0, 1, 2, 0, 1, 2
		//   0x2218 (6 ints): 1, 0, 1, 0, 1, 0
		int[] pattern = ((baskets.Length == 3) ? new int[9] { 1, 0, 2, 0, 1, 2, 0, 1, 2 } : new int[6] { 1, 0, 1, 0, 1, 0 });
		int num = UnityEngine.Random.Range(0, 3);
		bool active = num == 0;
		int num2 = 0;
		int[] counts;
		if (num == 0)
		{
			// HYPOTHESIS: counts length was lost; baskets.Length is used.
			counts = new int[baskets.Length];
		}
		else
		{
			num2 = UnityEngine.Random.Range(0, pattern.Length + 1);
			// HYPOTHESIS: counts length was lost; baskets.Length is used.
			counts = new int[baskets.Length];
			for (int i = 0; i < num2; i++)
			{
				counts[pattern[i]]++;
			}
		}
		for (int j = 0; j < baskets.Length; j++)
		{
			if (baskets[j] != null)
			{
				for (int k = 0; k < 3; k++)
				{
					baskets[j].transform.GetChild(k).gameObject.SetActive(k < counts[j]);
				}
			}
		}
		int towelCount;
		if (num == 0)
		{
			towelCount = UnityEngine.Random.Range(0, 3);
		}
		else
		{
			int q = (pattern.Length - num2) / pattern.Length;
			float f = (float)q * 3f;
			// HYPOTHESIS: lifted call 0x1803EDE40 is a float-to-int conversion;
			// reachable f is exactly 0f or 3f, so Mathf.RoundToInt is safe.
			towelCount = Mathf.RoundToInt(f);
		}
		GameObject[] towels = new GameObject[3] { towelStation_Towel1, towelStation_Towel2, towelStation_Towel3 };
		for (int l = 0; l < towels.Length; l++)
		{
			towels[l].SetActive(l < towelCount);
		}
		washingMachine_vibration.SetActive(active);
		washingMachine_Content.SetActive(active);
	}

	public MapManager()
	{
		// Field initializers above mirror the lifted .ctor stores:
		// moveDuration = 2f, lobby = (0, 0), hall = (-650, -269),
		// landryRoom = (-169, -447).
	}
}

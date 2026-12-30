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
using Debug = UnityEngine.Debug;

public class MapManager : MonoBehaviour
{
	[CompilerGenerated]
	private sealed class _003CMoveCoroutine_003Ed__74 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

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
			((IDisposable)this).Dispose();
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private unsafe bool MoveNext()
		{
			//IL_0014: Expected I4, but got I8
			//IL_046a: Expected I4, but got I8
			//IL_0ac4: Expected I4, but got Obj
			//IL_08ee: Expected VT, but got I
			//IL_0a0d: Expected Obj, but got I4
			//IL_0191: Expected Obj, but got VT
			//IL_01ae: Expected Obj, but got I
			//IL_01de: Invalid comparison between F4 and Obj
			//IL_0245: Expected Obj, but got VT
			//IL_0262: Expected Obj, but got I
			//IL_029d: Invalid comparison between F4 and Obj
			//IL_0333: Expected Obj, but got I4
			//IL_033b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0340: Expected Obj, but got Unknown
			//IL_035a: Expected Obj, but got I4
			//IL_0411: Expected F4, but got I4
			//IL_09c3: Expected VT, but got Ref
			//IL_09cb: Expected F4, but got VT
			//IL_0a5a: Expected Obj, but got I4
			//IL_03f8: Expected F4, but got I4
			//IL_05fa: Expected VT, but got Ref
			//IL_03d7: Expected F4, but got VT
			//IL_03df: Expected F4, but got VT
			//IL_06e8: Expected F4, but got I4
			//IL_0724: Expected F4, but got I4
			//IL_0c4e: Expected Obj, but got I4
			//IL_087d: Expected F4, but got I4
			//IL_07aa: Expected F4, but got I4
			//IL_08b9: Expected F4, but got I4
			//IL_07fe: Expected F4, but got I4
			MapManager mapManager = _003C_003E4__this;
			Vector2 vector = default;
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null && (object)mapManager.blockingImage != null)
				{
					mapManager.blockingImage.SetActive(value: true);
					int num = (_003CtoBGM_003E5__2 = _003C_003E4__this.GetBGMByPosition(vector));
					bool flag;
					if (num < 0)
					{
						flag = false;
					}
					else
					{
						bool flag2 = _003C_003E4__this.IsPlayingBGM(num);
						flag = (byte)((flag2 ? 1u : 0u) ^ 1u) != 0;
					}
					_003CchangeBGM_003E5__3 = flag;
					if (flag)
					{
						if ((object)mapManager.soundManager == null)
						{
							goto IL_0ab6;
						}
						mapManager.soundManager.StopBGM();
					}
					mapManager.isMoving = true;
					if ((object)mapManager.mapRectTransform != null)
					{
						Vector2 anchoredPosition = mapManager.mapRectTransform.anchoredPosition;
						_003CstartPosition_003E5__4 = anchoredPosition;
						_003CendPosition_003E5__5 = toPosition;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager+<MoveCoroutine>d__74)+2C]");
						_ = 0;
						object obj = fromPosition - mapManager.lobby;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager+<MoveCoroutine>d__74)+34]");
						nint num2 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rdi_v1 (MapManager)+7C]");
						object obj2 = num2 - 0;
						object obj3 = obj2 * obj2;
						object obj4 = obj * obj;
						object obj5 = obj3 + obj4;
						bool flag3 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj5);
						float num3 = 9.9999994E-11f - (float)obj5;
						bool flag4 = num3 == 0f;
						bool flag5 = !flag3;
						bool flag6 = !flag4;
						bool flag7 = (_003CisFromLobby_003E5__6 = flag6 & flag5);
						object obj6 = toPosition - mapManager.lobby;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager+<MoveCoroutine>d__74)+2C]");
						nint num4 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v37 @ rdi_v1 (MapManager)+7C]");
						object obj7 = num4 - 0;
						object obj8 = obj7 * obj7;
						_003CstartAlpha_003E5__8 = 0f;
						object obj9 = obj6 * obj6;
						object obj10 = obj8 + obj9;
						bool flag8 = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj10);
						float num5 = 9.9999994E-11f - (float)obj10;
						bool flag9 = num5 == 0f;
						bool flag10 = !flag8;
						bool flag11 = !flag9;
						bool flag12 = (_003CisToLobby_003E5__7 = flag11 & flag10);
						float num6;
						if (flag7 && !flag12)
						{
							num6 = 1f;
						}
						else
						{
							object obj11 = (flag7 ? 1 : 0) ^ 1;
							object obj12 = flag12 & obj11;
							bool flag13 = obj12 == null;
							object obj13 = !flag13;
							if (obj13 == null)
							{
								if (mapManager.bgBlackImage != null)
								{
									if ((object)mapManager.bgBlackImage == null)
									{
										goto IL_0ab6;
									}
									Color color = mapManager.bgBlackImage.color;
									_003CstartAlpha_003E5__8 = (float)vector;
									num6 = (float)vector;
								}
								else
								{
									_003CstartAlpha_003E5__8 = 0f;
									num6 = 0f;
								}
							}
							else
							{
								_003CstartAlpha_003E5__8 = 1f;
								num6 = 0f;
							}
						}
						_003CendAlpha_003E5__9 = num6;
						CanvasGroup canvasGroupByPosition = _003C_003E4__this.GetCanvasGroupByPosition(vector);
						_003CfromCanvasGroup_003E5__10 = canvasGroupByPosition;
						CanvasGroup canvasGroupByPosition2 = _003C_003E4__this.GetCanvasGroupByPosition(vector);
						_003CtoCanvasGroup_003E5__11 = canvasGroupByPosition2;
						_003CelapsedTime_003E5__12 = 0f;
						float num7 = 9.9999994E-11f;
						goto IL_0489;
					}
				}
			}
			else
			{
				if (_003C_003E1__state != 1)
				{
					goto IL_0b52;
				}
				_003C_003E1__state = -1;
				if ((object)_003C_003E4__this != null)
				{
					goto IL_0489;
				}
			}
			goto IL_0ab6;
			IL_0ab6:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
			IL_0d4d:
			mapManager.isMoving = false;
			if ((object)mapManager.blockingImage == null)
			{
				goto IL_0ab6;
			}
			mapManager.blockingImage.SetActive(value: false);
			bool flag14 = !_003CchangeBGM_003E5__3;
			object obj14 = 0;
			if (!flag14)
			{
				if ((object)mapManager.soundManager == null)
				{
					goto IL_0ab6;
				}
				mapManager.soundManager.PlayBGM(_003CtoBGM_003E5__2);
				obj14 = 0;
			}
			Action onMoveComplete = mapManager.OnMoveComplete;
			mapManager.OnMoveComplete = null;
			if (mapManager.OnMoveComplete != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v354.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
			}
			Action<Vector2> action = mapManager.m_Arrived;
			if (mapManager.m_Arrived != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v380 @ rcx_v14 (System.Action`1<UnityEngine.Vector2>)+18] (should have been resolved before IL gen)");
			}
			goto IL_0b52;
			IL_0ce6:
			float num8;
			_003C_003E4__this.SetCanvasGroupAlpha(mapManager.gaugeBarCanvasGroup, num8);
			goto IL_08be;
			IL_05ff:
			float num9;
			if (_003CfromCanvasGroup_003E5__10 != null && _003CtoCanvasGroup_003E5__11 != null && _003CfromCanvasGroup_003E5__10 != _003CtoCanvasGroup_003E5__11)
			{
				float num10;
				if (0f > num9)
				{
					num10 = 0f;
				}
				else
				{
					num10 = ((num9 > 1f) ? 1f : num9);
				}
				float num11 = num10 * -1f;
				float alpha = num11 + 1f;
				_003C_003E4__this.SetCanvasGroupAlpha(_003CfromCanvasGroup_003E5__10, alpha);
				float num12 = num9 + num9;
				if (!(0f > num12))
				{
					if (num12 > 1f)
					{
						num12 = 1f;
					}
				}
				else
				{
					num12 = 0f;
				}
				_003C_003E4__this.SetCanvasGroupAlpha(_003CtoCanvasGroup_003E5__11, num12);
				bool flag15 = !_003CisFromLobby_003E5__6;
				if (!flag15)
				{
					if (!_003CisToLobby_003E5__7)
					{
						float num13;
						if (0f > num9)
						{
							num13 = 0f;
						}
						else
						{
							num13 = ((num9 > 1f) ? 1f : num9);
						}
						float num14 = num13 * -1f;
						float alpha2 = num14 + 1f;
						_003C_003E4__this.SetCanvasGroupAlpha(mapManager.iconCanvasGroup, alpha2);
						if (!(0f > num9))
						{
							if (num9 > 1f)
							{
								float num15 = 1f * -1f;
								num8 = num15 + 1f;
								goto IL_0ce6;
							}
						}
						else
						{
							num9 = 0f;
						}
						float num16 = num9 * -1f;
						num8 = num16 + 1f;
						goto IL_0ce6;
					}
					flag15 = !_003CisFromLobby_003E5__6;
				}
				object obj15 = _003CisToLobby_003E5__7 & flag15;
				if (obj15 != null)
				{
					float num17 = num9 + num9;
					if (!(0f > num17))
					{
						if (num17 > 1f)
						{
							num17 = 1f;
						}
					}
					else
					{
						num17 = 0f;
					}
					_003C_003E4__this.SetCanvasGroupAlpha(mapManager.iconCanvasGroup, num17);
					num8 = num9 + num9;
					if (!(0f > num8))
					{
						if (num8 > 1f)
						{
							num8 = 1f;
						}
					}
					else
					{
						num8 = 0f;
					}
					goto IL_0ce6;
				}
			}
			goto IL_08be;
			IL_08be:
			_003C_003E2__current = null;
			_003C_003E1__state = 1;
			return true;
			IL_0489:
			object obj16 = default;
			if (mapManager.moveDuration > _003CelapsedTime_003E5__12)
			{
				float deltaTime = Time.deltaTime;
				num9 = (_003CelapsedTime_003E5__12 = deltaTime + _003CelapsedTime_003E5__12) / mapManager.moveDuration;
				if (0f > num9 || !(num9 > 1f))
				{
				}
				if ((object)mapManager.mapRectTransform != null)
				{
					mapManager.mapRectTransform.anchoredPosition = vector;
					if (!(mapManager.bgBlackImage != null))
					{
						goto IL_05ff;
					}
					if (0f > num9 || !(num9 > 1f))
					{
					}
					if ((object)mapManager.bgBlackImage != null)
					{
						Color color2 = mapManager.bgBlackImage.color;
						if ((object)mapManager.bgBlackImage != null)
						{
							mapManager.bgBlackImage.color = (Color)(&obj16);
							goto IL_05ff;
						}
					}
				}
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager+<MoveCoroutine>d__74)+4C]");
				Vector2 vector2 = (Vector2)0;
				if ((object)mapManager.mapRectTransform != null)
				{
					mapManager.mapRectTransform.anchoredPosition = vector;
					bool flag16 = mapManager.bgBlackImage != null;
					bool flag17 = !flag16;
					Vector2 vector3 = vector;
					if (flag17)
					{
						goto IL_0d4d;
					}
					if ((object)mapManager.bgBlackImage != null)
					{
						Color color3 = mapManager.bgBlackImage.color;
						if ((object)mapManager.bgBlackImage != null)
						{
							mapManager.bgBlackImage.color = (Color)(&obj16);
							float num7 = (float)vector;
							vector3 = vector;
							vector2 = vector;
							goto IL_0d4d;
						}
					}
				}
			}
			goto IL_0ab6;
			IL_0b52:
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
	public Vector2 lobby = (Vector2)0;

	public Vector2 hall = (Vector2)3290595328L;

	public Vector2 landryRoom;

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

	[CompilerGenerated]
	private Action<Vector2> m_Arrived;

	private bool isMoving;

	private Vector2 currentTarget;

	public Vector2 WL
	{
		get
		{
			//IL_006e: Expected VT, but got Obj
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					Vector2 result = default;
					if (nowPlayer.shopLevel >= 3)
					{
						return result;
					}
					return result;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (Vector2)ex;
		}
	}

	public Vector2 ML
	{
		get
		{
			//IL_006e: Expected VT, but got Obj
			DataManager instance = DataManager.instance;
			if ((object)DataManager.instance != null)
			{
				PlayerData nowPlayer = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					Vector2 result = default;
					if (nowPlayer.shopLevel >= 3)
					{
						return result;
					}
					return result;
				}
			}
			NullReferenceException ex = new NullReferenceException();
			return (Vector2)ex;
		}
	}

	public event Action<Vector2> Arrived
	{
		[CompilerGenerated]
		add
		{
			//IL_006f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0074: Expected Obj, but got Unknown
			object obj = this + 528;
			Delegate obj2 = this.m_Arrived;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj3 = Delegate.Combine(obj2, value);
				bool flag = (object)obj3 == null;
				Delegate obj4 = obj3;
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					if ((object)obj4 == null)
					{
						break;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj5 != obj2;
				obj2 = obj5;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}
		[CompilerGenerated]
		remove
		{
			//IL_006f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0074: Expected Obj, but got Unknown
			object obj = this + 528;
			Delegate obj2 = this.m_Arrived;
			Delegate obj5 = default;
			while (true)
			{
				Delegate obj3 = Delegate.Remove(obj2, value);
				bool flag = (object)obj3 == null;
				Delegate obj4 = obj3;
				if (!flag)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					if ((object)obj4 == null)
					{
						break;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag2 = (object)obj5 != obj2;
				obj2 = obj5;
				if (!flag2)
				{
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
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
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (nowPlayer._shopState != 1)
		{
			DataManager instance2 = DataManager.instance;
			PlayerData nowPlayer2 = instance2.nowPlayer;
			if (nowPlayer2._shopState == 2)
			{
				SetLobbyForClosed();
			}
		}
		else
		{
			arrow_msgRoom.SetActive(value: false);
		}
		RefreshAfterMassageButtons();
		currentTarget = lobby;
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+7C]");
		_ = 0;
		Vector2 position = default;
		int bGMByPosition = GetBGMByPosition(position);
		if (bGMByPosition >= 0 && !IsPlayingBGM(bGMByPosition))
		{
			soundManager.PlayBGM(bGMByPosition);
		}
		LobbyEasterEggs.SetLampLit(lampOn, lit: true);
		GameObject host = gameObject;
		LobbyEasterEggs.Attach(host, lampOn, danaSD);
		SetMapExpansion();
		Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 273 Invalid \"Jump target not found in method: 0x1804140A0\"");
		throw new NullReferenceException();
	}

	public void MoveTo(string mapName)
	{
		//IL_005c: Expected Obj, but got I
		//IL_00a7: Expected Obj, but got I
		//IL_00f2: Expected Obj, but got I
		Vector2 toPosition;
		Vector2 vector;
		object obj;
		object obj2 = default;
		switch (mapName.ToLower())
		{
		case "lobby":
			toPosition = lobby;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+7C]");
			obj = 0;
			break;
		case "hall":
			toPosition = hall;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+84]");
			obj = 0;
			break;
		case "landryroom":
			toPosition = landryRoom;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+8C]");
			obj = 0;
			break;
		case "wl":
			vector = WL;
			goto IL_016e;
		case "ml":
			vector = ML;
			goto IL_016e;
		default:
			{
				string message = "Unknown map name: " + mapName;
				Debug.LogWarning(message);
				return;
			}
			IL_016e:
			obj = obj2;
			toPosition = vector;
			break;
		}
		if (!isMoving)
		{
			_003CMoveCoroutine_003Ed__74 obj3 = new _003CMoveCoroutine_003Ed__74(0);
			obj3._003C_003E1__state = 0;
			obj3._003C_003E4__this = this;
			obj3.fromPosition = currentTarget;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+220]");
			_ = 0;
			obj3.toPosition = toPosition;
			Coroutine coroutine = StartCoroutine(obj3);
			currentTarget = toPosition;
		}
	}

	public void MoveToPosition(Vector2 targetPosition)
	{
		if (!isMoving)
		{
			_003CMoveCoroutine_003Ed__74 obj = new _003CMoveCoroutine_003Ed__74(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.toPosition = targetPosition;
			obj.fromPosition = currentTarget;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+220]");
			_ = 0;
			Coroutine coroutine = StartCoroutine(obj);
			currentTarget = targetPosition;
		}
	}

	[IteratorStateMachine(typeof(_003CMoveCoroutine_003Ed__74))]
	private IEnumerator MoveCoroutine(Vector2 fromPosition, Vector2 toPosition)
	{
		_003CMoveCoroutine_003Ed__74 obj = new _003CMoveCoroutine_003Ed__74(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.fromPosition = fromPosition;
		obj.toPosition = toPosition;
		return obj;
	}

	private int GetBGMByPosition(Vector2 position)
	{
		//IL_02d3: Expected I4, but got Obj
		//IL_0044: Unknown result type (might be due to invalid IL or missing references)
		//IL_0049: Expected Obj, but got Unknown
		//IL_0058: Expected Obj, but got VT
		//IL_0088: Invalid comparison between F4 and Obj
		//IL_00ab: Expected Obj, but got VT
		//IL_00bb: Unknown result type (might be due to invalid IL or missing references)
		//IL_00c0: Expected Obj, but got Unknown
		//IL_00f0: Invalid comparison between F4 and Obj
		//IL_0113: Expected Obj, but got VT
		//IL_0123: Unknown result type (might be due to invalid IL or missing references)
		//IL_0128: Expected Obj, but got Unknown
		//IL_0158: Invalid comparison between F4 and Obj
		//IL_0183: Expected Obj, but got VT
		//IL_01c0: Invalid comparison between F4 and Obj
		//IL_01eb: Expected Obj, but got VT
		//IL_0228: Invalid comparison between F4 and Obj
		//IL_0249: Expected I4, but got I8
		DataManager instance = DataManager.instance;
		int result;
		if ((object)DataManager.instance != null)
		{
			PlayerData nowPlayer = instance.nowPlayer;
			if (instance.nowPlayer != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+8C]");
				object obj2 = default;
				object obj = obj2 - 0;
				object obj3 = position - landryRoom;
				object obj4 = obj * obj;
				object obj5 = obj3 * obj3;
				object obj6 = obj4 + obj5;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6))
				{
					object obj7 = position - lobby;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+7C]");
					object obj8 = obj2 - 0;
					object obj9 = obj8 * obj8;
					object obj10 = obj7 * obj7;
					object obj11 = obj9 + obj10;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj11))
					{
						object obj12 = position - hall;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+84]");
						object obj13 = obj2 - 0;
						object obj14 = obj13 * obj13;
						object obj15 = obj12 * obj12;
						object obj16 = obj14 + obj15;
						if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj16))
						{
							Vector2 mL = ML;
							object obj17 = position - mL;
							object obj19 = default;
							object obj18 = obj2 - obj19;
							object obj20 = obj18 * obj18;
							object obj21 = obj17 * obj17;
							object obj22 = obj20 + obj21;
							if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj22))
							{
								Vector2 wL = WL;
								object obj23 = position - wL;
								object obj24 = obj2 - obj19;
								object obj25 = obj24 * obj24;
								object obj26 = obj23 * obj23;
								object obj27 = obj25 + obj26;
								if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj27))
								{
									result = -1;
									goto IL_02d8;
								}
							}
						}
					}
					result = ((nowPlayer._shopState == 2) ? 1 : 2);
				}
				else
				{
					bool flag = nowPlayer._shopState == 2;
					result = 1;
					if (!flag)
					{
						result = 4;
					}
				}
				goto IL_02d8;
			}
		}
		NullReferenceException ex = new NullReferenceException();
		return (int)ex;
		IL_02d8:
		return result;
	}

	private bool IsPlayingBGM(int index)
	{
		//IL_0241: Expected I4, but got Obj
		if (this.soundManager != null)
		{
			SoundManager soundManager = this.soundManager;
			if ((object)this.soundManager == null)
			{
				goto IL_0233;
			}
			if (soundManager.BGM != null)
			{
				SoundManager soundManager2 = this.soundManager;
				if ((object)this.soundManager == null)
				{
					goto IL_0233;
				}
				if (soundManager2.bgmClips != null && index >= 0)
				{
					AudioClip[] bgmClips = soundManager2.bgmClips;
					if (index < bgmClips.Length)
					{
						if ((object)soundManager2.BGM != null)
						{
							bool isPlaying = soundManager2.BGM.isPlaying;
							if (!isPlaying)
							{
								return isPlaying;
							}
							SoundManager soundManager3 = this.soundManager;
							if ((object)this.soundManager != null && (object)soundManager3.BGM != null)
							{
								AudioClip clip = soundManager3.BGM.clip;
								SoundManager soundManager4 = this.soundManager;
								if ((object)this.soundManager != null)
								{
									AudioClip[] bgmClips2 = soundManager4.bgmClips;
									if (soundManager4.bgmClips != null)
									{
										return clip == bgmClips2[index];
									}
								}
							}
						}
						goto IL_0233;
					}
				}
			}
		}
		return true;
		IL_0233:
		NullReferenceException ex = new NullReferenceException();
		return (byte)(int)ex != 0;
	}

	private void SyncBGM()
	{
		Vector2 position = default;
		int bGMByPosition = GetBGMByPosition(position);
		if (bGMByPosition >= 0 && !IsPlayingBGM(bGMByPosition))
		{
			soundManager.PlayBGM(bGMByPosition);
		}
	}

	private CanvasGroup GetCanvasGroupByPosition(Vector2 position)
	{
		//IL_0010: Unknown result type (might be due to invalid IL or missing references)
		//IL_0015: Expected Obj, but got Unknown
		//IL_0024: Expected Obj, but got VT
		//IL_0054: Invalid comparison between F4 and Obj
		//IL_0077: Expected Obj, but got VT
		//IL_0087: Unknown result type (might be due to invalid IL or missing references)
		//IL_008c: Expected Obj, but got Unknown
		//IL_00bc: Invalid comparison between F4 and Obj
		//IL_00df: Expected Obj, but got VT
		//IL_00ef: Unknown result type (might be due to invalid IL or missing references)
		//IL_00f4: Expected Obj, but got Unknown
		//IL_0124: Invalid comparison between F4 and Obj
		//IL_014f: Expected Obj, but got VT
		//IL_018c: Invalid comparison between F4 and Obj
		//IL_01b7: Expected Obj, but got VT
		//IL_01f4: Invalid comparison between F4 and Obj
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+7C]");
		object obj2 = default;
		object obj = obj2 - 0;
		object obj3 = position - lobby;
		object obj4 = obj * obj;
		object obj5 = obj3 * obj3;
		object obj6 = obj4 + obj5;
		if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6))
		{
			object obj7 = position - hall;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+84]");
			object obj8 = obj2 - 0;
			object obj9 = obj8 * obj8;
			object obj10 = obj7 * obj7;
			object obj11 = obj9 + obj10;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj11))
			{
				object obj12 = position - landryRoom;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [this @ rcx (MapManager)+8C]");
				object obj13 = obj2 - 0;
				object obj14 = obj13 * obj13;
				object obj15 = obj12 * obj12;
				object obj16 = obj14 + obj15;
				if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj16))
				{
					Vector2 wL = WL;
					object obj17 = position - wL;
					object obj18 = obj2 - obj2;
					object obj19 = obj18 * obj18;
					object obj20 = obj17 * obj17;
					object obj21 = obj19 + obj20;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj21))
					{
						Vector2 mL = ML;
						object obj22 = position - mL;
						object obj23 = obj2 - obj2;
						object obj24 = obj23 * obj23;
						object obj25 = obj22 * obj22;
						object obj26 = obj24 + obj25;
						if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj26))
						{
							return null;
						}
						return MLCanvasGroup;
					}
					return WLCanvasGroup;
				}
				return landryRoomCanvasGroup;
			}
			return hallCanvasGroup;
		}
		return lobbyCanvasGroup;
	}

	private void SetCanvasGroupAlpha(CanvasGroup canvasGroup, float alpha)
	{
		if (!(canvasGroup != null))
		{
			return;
		}
		canvasGroup.alpha = alpha;
		if (0f < alpha)
		{
			GameObject gameObject = canvasGroup.gameObject;
			if (!gameObject.activeInHierarchy)
			{
				GameObject gameObject2 = canvasGroup.gameObject;
				gameObject2.SetActive(value: true);
			}
		}
		else
		{
			GameObject gameObject3 = canvasGroup.gameObject;
			gameObject3.SetActive(value: false);
		}
	}

	private void SetLobbyForAfterMSG()
	{
		arrow_msgRoom.SetActive(value: false);
	}

	public void EnterNightMode()
	{
		Action onBlack = () =>
		{
			DataManager instance = DataManager.instance;
			instance.nowPlayer.shopState = 2;
			SetLobbyForClosed();
			RefreshAfterMassageButtons();
			Vector2 position = default;
			int bGMByPosition = GetBGMByPosition(position);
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
		//IL_008f: Expected Obj, but got I4
		//IL_0100: Expected Obj, but got I4
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		if (goHomeButton != null)
		{
			bool active;
			if (nowPlayer._shopState == 1)
			{
				active = (byte)nowPlayer._shopState != 0;
			}
			else
			{
				object obj = nowPlayer._shopState - 2;
				bool flag = obj == null;
				active = flag;
			}
			goHomeButton.SetActive(active);
		}
		if (maintainButton != null)
		{
			object obj2 = nowPlayer._shopState - 1;
			bool active2 = obj2 == null;
			maintainButton.SetActive(active2);
		}
	}

	private void SetLobbyForClosed()
	{
		arrow_msgRoom.SetActive(value: false);
		LobbyEasterEggs.SetLampLit(lampOn, lit: true);
		mirror.SetActive(value: false);
		mirror_night.SetActive(value: true);
		night.SetActive(value: true);
		WLLockerlamp12.SetActive(value: true);
		WLLockerlamp34.SetActive(value: true);
		MLLockerlamp12.SetActive(value: true);
		MLLockerlamp34.SetActive(value: true);
		danaSD.SetActive(value: false);
	}

	private void SetMapExpansion()
	{
		DataManager instance = DataManager.instance;
		PlayerData nowPlayer = instance.nowPlayer;
		GameObject mL;
		bool active;
		if (nowPlayer.shopLevel >= 3)
		{
			arrow_ML12.SetActive(value: false);
			goWL12.SetActive(value: false);
			WL12.SetActive(value: false);
			ML12.SetActive(value: false);
			arrow_ML345.SetActive(value: true);
			goWL345.SetActive(value: true);
			WL345.SetActive(value: true);
			mL = ML345;
			active = true;
		}
		else
		{
			arrow_ML12.SetActive(value: true);
			goWL12.SetActive(value: true);
			WL12.SetActive(value: true);
			ML12.SetActive(value: true);
			arrow_ML345.SetActive(value: false);
			goWL345.SetActive(value: false);
			WL345.SetActive(value: false);
			mL = ML345;
			active = false;
		}
		mL.SetActive(active);
		if (nowPlayer.shopLevel != 1)
		{
			if (nowPlayer.shopLevel != 2)
			{
				Image bG_ML;
				Sprite sprite;
				if (nowPlayer.shopLevel != 3)
				{
					if (nowPlayer.shopLevel < 4)
					{
						return;
					}
					BG_ML.sprite = BG_ML45;
					BG_WL.sprite = BG_WL45;
					DataManager instance2 = DataManager.instance;
					PlayerData nowPlayer2 = instance2.nowPlayer;
					if (!nowPlayer2.seeThrough)
					{
						goto IL_0273;
					}
					bG_ML = BG_ML;
					sprite = BG_ML45_ST;
				}
				else
				{
					BG_ML.sprite = BG_ML3;
					BG_WL.sprite = BG_WL3;
					DataManager instance3 = DataManager.instance;
					PlayerData nowPlayer3 = instance3.nowPlayer;
					if (!nowPlayer3.seeThrough)
					{
						goto IL_0273;
					}
					bG_ML = BG_ML;
					sprite = BG_ML3_ST;
				}
				bG_ML.sprite = sprite;
				goto IL_0273;
			}
			BG_ML.sprite = BG_ML2;
			BG_WL.sprite = BG_WL2;
			hall_MLFloor.sprite = hall_MLFloor2;
			return;
		}
		BG_ML.sprite = BG_ML1;
		BG_WL.sprite = BG_WL1;
		hall_MLFloor.sprite = hall_MLFloor1;
		return;
		IL_0273:
		hall_MLFloor.sprite = hall_MLFloor3;
	}

	public void OnLaundryBasketClicked()
	{
		LaundryBasketTalk.Play(this);
	}

	public void UpdateBasketTowelVisuals()
	{
		//IL_01fd: Expected Obj, but got I4
		//IL_020b: Expected I, but got Obj
		//IL_017a: Expected Obj, but got I4
		//IL_0188: Expected I, but got Obj
		//IL_047e: Expected Obj, but got I4
		//IL_0488: Unknown result type (might be due to invalid IL or missing references)
		//IL_048d: Expected I4, but got Unknown
		//IL_02a3: Expected Obj, but got I4
		//IL_046a: Expected Obj, but got I4
		//IL_02dd: Expected Obj, but got I
		//IL_02ea: Expected Obj, but got I4
		//IL_0326: Expected Obj, but got I
		//IL_036c: Expected Obj, but got I
		//IL_0389: Unknown result type (might be due to invalid IL or missing references)
		//IL_038e: Expected I4, but got Unknown
		//IL_03fd: Expected Obj, but got I4
		//IL_0405: Expected I, but got Obj
		//IL_0538: Expected Obj, but got I4
		//IL_054d: Unknown result type (might be due to invalid IL or missing references)
		//IL_0552: Expected I4, but got Unknown
		if (basket3 != null)
		{
			object obj = new GameObject[3] { basket1, basket2, basket3 };
		}
		else
		{
			object obj = new GameObject[2] { basket1, basket2 };
		}
		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rbx_v2+18]");
		int[] array;
		RuntimeFieldHandle fldHandle;
		if ((nint)0 == 3)
		{
			array = new int[9];
			fldHandle = __ldtoken(_003CPrivateImplementationDetails_003E._318BF0EB0E3BBE58272210A565DCAC652F3A4209E60732318B0B2595B096B0CB);
		}
		else
		{
			array = new int[6];
			fldHandle = __ldtoken(_003CPrivateImplementationDetails_003E._605390E5A369EE568B19EAD1733AF824C7C1D286D7D24B86283238FC44A99334);
		}
		RuntimeHelpers.InitializeArray(array, fldHandle);
		int num = UnityEngine.Random.Range(0, 3);
		bool active = num == 0;
		int num2;
		int i;
		if (num == 0)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rbx_v2+18]");
			int[] array2 = new int[0];
			object obj2 = array2;
			num2 = 0;
			i = 0;
			object obj3 = 0;
			nint num3 = (nint)typeof(int[]);
		}
		else
		{
			int maxExclusive = array.Length + 1;
			int num4 = UnityEngine.Random.Range(0, maxExclusive);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rbx_v2+18]");
			int[] array3 = new int[0];
			bool flag = num4 <= 0;
			object obj2 = array3;
			num2 = num4;
			i = 0;
			object obj3 = 0;
			nint num3 = (nint)typeof(int[]);
			if (!flag)
			{
				int num5 = 0;
				bool flag2;
				do
				{
					num3 = array[num5];
					int num6 = array3[num3] + 1;
					array3[num3] = num6;
					num5++;
					flag2 = num5 < num4;
					obj2 = array3;
					num2 = num4;
					i = 0;
					obj3 = 0;
				}
				while (flag2);
			}
		}
		int num7 = i;
		int num8 = i;
		while (true)
		{
			int num9 = num8;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rbx_v2+18]");
			if ((nint)num9 >= (nint)0)
			{
				break;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rbx_v2+20+v130 @ rdi_v3 (System.Int32)*8]");
			bool flag3 = (UnityEngine.Object)0 != null;
			object obj3 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rbx_v2+20+v130 @ rdi_v3 (System.Int32)*8]");
			nint num3 = 0;
			if (flag3)
			{
				int num10 = i;
				bool flag6;
				do
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v161 @ rbx_v2+20+v130 @ rdi_v3 (System.Int32)*8]");
					Transform transform = ((GameObject)0).transform;
					Transform child = transform.GetChild(num10);
					GameObject gameObject = child.gameObject;
					int num11 = num10;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v138 @ rbp_v1+20+v130 @ rdi_v3 (System.Int32)*4]");
					object obj4 = (nint)num11 - (nint)0;
					int num12 = num10;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v138 @ rbp_v1+20+v130 @ rdi_v3 (System.Int32)*4]");
					int num13 = (int)((nint)num12 ^ (nint)0);
					int num14 = num10 ^ obj4;
					int num15 = num13 & num14;
					bool flag4 = num15 < 0;
					bool flag5 = (nint)obj4 < 0;
					bool active2 = flag5 != flag4;
					gameObject.SetActive(active2);
					num10++;
					flag6 = num10 < 3;
					obj3 = 0;
					num3 = (nint)gameObject;
				}
				while (flag6);
			}
			num7++;
			num8 = num7;
		}
		int num16 = default;
		if (num == 0)
		{
			num16 = UnityEngine.Random.Range(0, 3);
			object obj3 = 0;
		}
		else
		{
			object obj5 = array.Length - num2;
			int num17 = obj5 / array.Length;
			float num18 = (float)num17 * 3f;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
		}
		for (GameObject[] array4 = new GameObject[3] { towelStation_Towel1, towelStation_Towel2, towelStation_Towel3 }; i < array4.Length; i++)
		{
			object obj6 = i - num16;
			int num19 = i ^ num16;
			int num20 = i ^ obj6;
			int num21 = num19 & num20;
			bool flag7 = num21 < 0;
			bool flag8 = (nint)obj6 < 0;
			bool active3 = flag8 != flag7;
			array4[i].SetActive(active3);
		}
		washingMachine_vibration.SetActive(active);
		washingMachine_Content.SetActive(active);
	}

	public MapManager()
	{
		//IL_0016: Expected VT, but got I4
		//IL_0025: Expected VT, but got I8
		//IL_003e: Expected VT, but got I8
		_ = 3280371712L;
		landryRoom = (Vector2)3274244096L;
		_ = 3286204416L;
	}
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class LobbyEasterEggs : MonoBehaviour
	{
		private enum PotLook
		{
			Normal = 0,
			Broken = 1,
			Gone = 2
		}

		[CompilerGenerated]
		private sealed class _003CBreak_003Ed__62 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LobbyEasterEggs _003C_003E4__this;

			public PlayerData p;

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
			public _003CBreak_003Ed__62(int _003C_003E1__state)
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
				//IL_0269: Expected I4, but got I8
				//IL_02cb: Expected I4, but got Obj
				//IL_0015: Expected Obj, but got I4
				//IL_010d: Expected I4, but got I8
				//IL_0052: Expected I4, but got I8
				//IL_0168: Expected Obj, but got I
				//IL_018d: Expected VT, but got Ref
				//IL_018d: Expected Obj, but got I
				//IL_01b9: Expected Obj, but got I
				MonoBehaviour monoBehaviour = _003C_003E4__this;
				bool flag = _003C_003E1__state == 0;
				if (!flag)
				{
					object obj = _003C_003E1__state - 1;
					if (!flag)
					{
						if ((nint)obj != 1)
						{
							goto IL_00f8;
						}
						_003C_003E1__state = -1;
						DialogueTrigger dialogueTrigger = UnityEngine.Object.FindAnyObjectByType<DialogueTrigger>();
						Action action = () =>
						{
							_003C_003E4__this.PlaySound(_003C_003E4__this.broomSweepSound);
							Action action2 = () =>
							{
								_003C_003E4__this.ShowPot(PotLook.Gone);
								_003C_003E4__this._potBusy = false;
								DataManager.instance.AutoSave();
							};
							if (FadeInOut.Instance == null)
							{
								IntPtr invoke_impl = ((Delegate)action2).invoke_impl;
								IntPtr method = ((Delegate)action2).method;
								IntPtr method_code = ((Delegate)action2).method_code;
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v144 @ rax_v13 (System.IntPtr) (should have been resolved before IL gen)");
							}
							FadeInOut.Instance.FadeThrough(action2);
						};
						if (!(dialogueTrigger != null))
						{
							if (action != null)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: v295.invoke_impl (System.IntPtr) (should have been resolved before IL gen)");
								return false;
							}
						}
						else if ((object)dialogueTrigger != null)
						{
							dialogueTrigger.Dana_PotBroken(action);
							goto IL_00f8;
						}
					}
					else
					{
						_003C_003E1__state = -1;
						if ((object)_003C_003E4__this != null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+A0]");
							if ((nint)0 != 0)
							{
								LobbyEasterEggs lobbyEasterEggs = _003C_003E4__this;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+A0]");
								lobbyEasterEggs.StopCoroutine((Coroutine)0);
								_ = 0;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+70]");
							if ((nint)0 != 0)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+70]");
								object obj2 = default;
								((Transform)0).localRotation = (Quaternion)(&obj2);
								_003C_003E4__this.ShowPot(PotLook.Broken);
								LobbyEasterEggs lobbyEasterEggs2 = _003C_003E4__this;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v32 @ rbx_v1 (UnityEngine.MonoBehaviour)+28]");
								lobbyEasterEggs2.PlaySound((AudioClip)0);
								PlayerData playerData = p;
								if (p != null)
								{
									playerData.lobbyPotBrokenOnce = true;
									PlayerData playerData2 = p;
									if (p != null)
									{
										playerData2.lobbyPotBrokenDay = playerData2.daysSinceArinArrived;
										WaitForSeconds waitForSeconds = new WaitForSeconds(0.7f);
										_003C_003E2__current = waitForSeconds;
										_003C_003E1__state = 2;
										return true;
									}
								}
							}
						}
					}
				}
				else
				{
					_003C_003E1__state = -1;
					if ((object)_003C_003E4__this != null)
					{
						_ = 1;
						WaitForSeconds waitForSeconds2 = new WaitForSeconds(0.3f);
						_003C_003E2__current = waitForSeconds2;
						_003C_003E1__state = 1;
						return true;
					}
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_00f8:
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

		[CompilerGenerated]
		private sealed class _003CFlicker_003Ed__52 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LobbyEasterEggs _003C_003E4__this;

			public bool scold;

			private bool _003Cstate_003E5__2;

			private float[] _003C_003E7__wrap2;

			private int _003C_003E7__wrap3;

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
			public _003CFlicker_003Ed__52(int _003C_003E1__state)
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
				//IL_0014: Expected I4, but got I8
				//IL_0094: Expected I4, but got I8
				//IL_023f: Expected I4, but got Obj
				LobbyEasterEggs lobbyEasterEggs = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					lobbyEasterEggs._lampBusy = true;
					lobbyEasterEggs.PlaySound(lobbyEasterEggs.lampFlickerSound);
					_003Cstate_003E5__2 = true;
					_003C_003E7__wrap2 = FlickerSteps;
					_003C_003E7__wrap3 = 0;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01cd;
					}
					int num = _003C_003E7__wrap3 + 1;
					_003C_003E7__wrap3 = num;
					_003C_003E1__state = -1;
				}
				float[] array = _003C_003E7__wrap2;
				if (_003C_003E7__wrap3 < array.Length)
				{
					float[] array2 = _003C_003E7__wrap2;
					int num2 = _003C_003E7__wrap3;
					if (_003C_003E7__wrap3 >= array2.Length)
					{
						IndexOutOfRangeException ex = new IndexOutOfRangeException();
						return (byte)(int)ex != 0;
					}
					SetLampLit(lit: _003Cstate_003E5__2 = !_003Cstate_003E5__2, lampOn: lobbyEasterEggs._lampOn);
					WaitForSeconds waitForSeconds = new WaitForSeconds(array2[num2]);
					_003C_003E2__current = waitForSeconds;
					_003C_003E1__state = 1;
					return true;
				}
				_003C_003E7__wrap2 = null;
				SetLampLit(lobbyEasterEggs._lampOn, lit: true);
				lobbyEasterEggs._lampBusy = false;
				if (scold)
				{
					lobbyEasterEggs.LampScold();
				}
				goto IL_01cd;
				IL_01cd:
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

		[CompilerGenerated]
		private sealed class _003CWobbleRoutine_003Ed__61 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LobbyEasterEggs _003C_003E4__this;

			private float _003Ct_003E5__2;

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
			public _003CWobbleRoutine_003Ed__61(int _003C_003E1__state)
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
				//IL_003b: Expected I4, but got I8
				//IL_0047: Expected F4, but got I4
				//IL_0082: Expected I4, but got I8
				//IL_01d6: Expected I4, but got Obj
				//IL_0123: Expected VT, but got Ref
				//IL_01b3: Expected VT, but got Ref
				//IL_0160: Expected VT, but got Ref
				LobbyEasterEggs lobbyEasterEggs = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = _003C_003E1__state;
					_003CWobbleRoutine_003Ed__61 obj = this;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01c2;
					}
					_003C_003E1__state = -1;
					float deltaTime = Time.deltaTime;
					float num = deltaTime + _003Ct_003E5__2;
					_003Ct_003E5__2 = num;
					_003CWobbleRoutine_003Ed__61 obj = null;
				}
				object obj2 = default;
				if (0.6f > _003Ct_003E5__2)
				{
					float num2 = _003Ct_003E5__2 / 0.6f;
					if ((object)_003C_003E4__this != null)
					{
						float num3 = num2 * 2.5f;
						float num4 = num3 * (float)Math.PI;
						float num5 = num4 + num4;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						Quaternion quaternion = Quaternion.Euler((Vector3)(&obj2));
						if ((object)lobbyEasterEggs._potPivot != null)
						{
							lobbyEasterEggs._potPivot.localRotation = (Quaternion)(&obj2);
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else if ((object)_003C_003E4__this != null && (object)lobbyEasterEggs._potPivot != null)
				{
					lobbyEasterEggs._potPivot.localRotation = (Quaternion)(&obj2);
					lobbyEasterEggs._wobble = null;
					goto IL_01c2;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
				IL_01c2:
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

		private const float LayerWidth = 3840f;

		private const float LayerHeight = 2160f;

		private static readonly Rect LampBox;

		private static readonly Rect PotBox;

		private static readonly Vector2 PotBase;

		private static readonly Rect SparkleBox;

		private const int BreakOnClick = 3;

		private const float WobbleAngle = 6f;

		private const float WobbleTime = 0.6f;

		private const float WobbleCycles = 2.5f;

		private const string PotBrokenDialogue = "Lobby/pot_broken";

		private const string LeaveItDialogue = "Lobby/pot_leave_it";

		private static readonly float[] FlickerSteps;

		private const int LampScoldOnClick = 3;

		private const float LampComboGap = 3f;

		private const string LampArinDialogue = "Lobby/lamp_arin";

		private const string LampDanaDialogue = "Lobby/lamp_dana";

		private const string LampSelfDialogue = "Lobby/lamp_self";

		private const string LampStopDialogue = "Lobby/lamp_stop";

		private int _lampCombo;

		private float _lampLastClick = -100f;

		private static int s_lampScoldedDate;

		[Tooltip("Played when the flower pot breaks")]
		[SerializeField]
		private AudioClip potBreakSound;

		[Tooltip("Played when the flower pot wobbles (not when it breaks)")]
		[SerializeField]
		private AudioClip potShakeSound;

		[Tooltip("Played when the lamp flickers")]
		[SerializeField]
		private AudioClip lampFlickerSound;

		[Tooltip("Played when Dana starts cleaning up the broken pot (her talk closes, the screen goes dark)")]
		[SerializeField]
		private AudioClip broomSweepSound;

		[Tooltip("Lobby background without the tree (shown while the broken pot is cleaned away)")]
		[SerializeField]
		private Sprite lobbyBackgroundNoTree;

		private GameObject _lampOn;

		private GameObject _danaSD;

		private Image _background;

		private Sprite _backgroundNormal;

		private RectTransform _potPivot;

		private RectTransform _potHit;

		private GameObject _potNormal;

		private GameObject _potBroken;

		private Image _sparkle;

		private int _potClicks;

		private bool _lampBusy;

		private bool _potBusy;

		private Coroutine _wobble;

		private static PlayerData Player
		{
			get
			{
				if (!(DataManager.instance != null))
				{
					return null;
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					return instance.nowPlayer;
				}
				return (PlayerData)(object)new NullReferenceException();
			}
		}

		private static bool BusinessHours
		{
			get
			{
				//IL_009f: Expected I4, but got Obj
				//IL_0072: Expected Obj, but got I4
				PlayerData player = Player;
				if (player == null)
				{
					return true;
				}
				PlayerData player2 = Player;
				if (player2 != null)
				{
					object obj = player2._shopState - 2;
					bool flag = obj == null;
					return !flag;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}

		private static bool ArinInLobby
		{
			get
			{
				//IL_00d2: Expected I4, but got Obj
				//IL_0062: Expected Obj, but got I
				//IL_00b5: Expected Obj, but got I
				UnityEngine.Object obj = ArinLobbyFlow.Instance;
				if (ArinLobbyFlow.Instance != null)
				{
					if ((object)ArinLobbyFlow.Instance != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v43 @ rbx_v1 (UnityEngine.Object)+48]");
						if (!((UnityEngine.Object)0 != null))
						{
							goto IL_00be;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v43 @ rbx_v1 (UnityEngine.Object)+48]");
						if ((nint)0 != 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v43 @ rbx_v1 (UnityEngine.Object)+48]");
							return ((GameObject)0).activeInHierarchy;
						}
					}
					NullReferenceException ex = new NullReferenceException();
					return (byte)(int)ex != 0;
				}
				goto IL_00be;
				IL_00be:
				return false;
			}
		}

		private bool DanaHere
		{
			get
			{
				//IL_0069: Expected I4, but got Obj
				bool flag = _danaSD != null;
				if (!flag)
				{
					return flag;
				}
				if ((object)_danaSD != null)
				{
					return _danaSD.activeInHierarchy;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}
		}

		public static void Attach(GameObject host, GameObject lampOn, GameObject danaSD)
		{
			if (host != null && lampOn != null)
			{
				LobbyEasterEggs component = host.GetComponent<LobbyEasterEggs>();
				bool flag = component == null;
				bool flag2 = !flag;
				LobbyEasterEggs lobbyEasterEggs = component;
				if (!flag2)
				{
					LobbyEasterEggs lobbyEasterEggs2 = host.AddComponent<LobbyEasterEggs>();
					lobbyEasterEggs = lobbyEasterEggs2;
				}
				lobbyEasterEggs.Init(lampOn, danaSD);
			}
		}

		public static void SetLampLit(GameObject lampOn, bool lit)
		{
			if (lampOn != null)
			{
				lampOn.SetActive(lit);
				Transform transform = lampOn.transform;
				Transform parent = transform.parent;
				UnityEngine.Object obj;
				if (parent != null)
				{
					Transform transform2 = lampOn.transform;
					Transform parent2 = transform2.parent;
					Transform transform3 = parent2.Find("Lamp_Off");
					obj = transform3;
				}
				else
				{
					obj = null;
				}
				if (obj != null)
				{
					GameObject gameObject = ((Component)obj).gameObject;
					bool active = (byte)((lit ? 1u : 0u) ^ 1u) != 0;
					gameObject.SetActive(active);
				}
			}
		}

		private unsafe void Init(GameObject lampOn, GameObject danaSD)
		{
			//IL_032a: Expected VT, but got Ref
			//IL_02f8: Expected VT, but got Ref
			_lampOn = lampOn;
			_danaSD = danaSD;
			Transform transform = lampOn.transform;
			Transform parent = transform.parent;
			if (parent != null)
			{
				Transform transform2 = parent.Find("LampHit");
				if (transform2 == null)
				{
					Rect rect = default;
					Vector2 parentPos = default;
					string text = default;
					GameObject gameObject = CreateOutline("LampOutline", parent, (Rect)(&rect), parentPos, text);
					UnityAction unityAction = OnLampClick;
					GameObject outline = default;
					RectTransform rectTransform = CreateHit("LampHit", parent, (Rect)(&rect), parentPos, (UnityAction)(object)text, outline);
				}
			}
			Transform transform3;
			if (parent != null)
			{
				Transform parent2 = parent.parent;
				transform3 = parent2;
			}
			else
			{
				transform3 = null;
			}
			Transform transform5;
			if (transform3 != null)
			{
				Transform transform4 = transform3.Find("BG_Lobby");
				transform5 = transform4;
			}
			else
			{
				transform5 = null;
			}
			if (transform5 != null && _background == null)
			{
				Image component = transform5.GetComponent<Image>();
				_background = component;
				if (_background != null)
				{
					Image background = _background;
					_backgroundNormal = background.sprite;
				}
			}
			bool flag = transform3 != null;
			bool flag2 = !flag;
			UnityEngine.Object obj = null;
			if (!flag2)
			{
				Transform transform6 = transform3.Find("FlowerPot");
				obj = transform6;
			}
			if (obj != null && _potPivot == null)
			{
				SetUpPot((Transform)obj);
			}
		}

		private unsafe void SetUpPot(Transform pot)
		{
			//IL_0133: Expected VT, but got Ref
			//IL_024e: Expected Obj, but got I4
			Transform transform = pot.Find("FlowerPot_Normal");
			Transform transform2 = pot.Find("FlowerPot_Broken");
			if (transform != null && transform2 != null)
			{
				GameObject potNormal = transform.gameObject;
				_potNormal = potNormal;
				GameObject potBroken = transform2.gameObject;
				_potBroken = potBroken;
				RectTransform potPivot = NewRect("PotPivot", pot);
				_potPivot = potPivot;
				Vector2 vector = default;
				_potPivot.anchoredPosition = vector;
				_potPivot.sizeDelta = vector;
				transform.SetParent(_potPivot, worldPositionStays: true);
				transform2.SetParent(_potPivot, worldPositionStays: true);
				UnityAction unityAction = OnPotClick;
				object obj = default;
				UnityAction onClick = default;
				GameObject outline = default;
				RectTransform potHit = CreateHit("PotHit", _potPivot, (Rect)(&obj), vector, onClick, outline);
				_potHit = potHit;
				RectTransform rectTransform = NewRect("PotSparkle", _potPivot);
				rectTransform.anchoredPosition = vector;
				rectTransform.sizeDelta = vector;
				GameObject gameObject = rectTransform.gameObject;
				Image sparkle = gameObject.AddComponent<Image>();
				_sparkle = sparkle;
				Sprite sprite = Resources.Load<Sprite>("LobbyProps/pot_sparkle");
				_sparkle.sprite = sprite;
				_sparkle.raycastTarget = false;
				GameObject gameObject2 = rectTransform.gameObject;
				gameObject2.SetActive(value: false);
				PlayerData player = Player;
				bool flag = player == null;
				bool flag2 = false;
				if (!flag)
				{
					object obj2 = player.lobbyPotBrokenDay - player.daysSinceArinArrived;
					bool flag3 = obj2 == null;
					flag2 = flag3;
				}
				PotLook look = (PotLook)((flag2 ? 1 : 0) * 2);
				ShowPot(look);
			}
		}

		private void ShowPot(PotLook look)
		{
			//IL_0036: Expected Obj, but got I4
			bool active = look == PotLook.Normal;
			_potNormal.SetActive(active);
			object obj = look - 1;
			bool active2 = obj == null;
			_potBroken.SetActive(active2);
			if (_sparkle != null)
			{
				GameObject gameObject = _sparkle.gameObject;
				bool active3;
				if (look != PotLook.Broken)
				{
					active3 = false;
				}
				else
				{
					Image sparkle = _sparkle;
					active3 = sparkle.sprite != null;
				}
				gameObject.SetActive(active3);
			}
			if (_potHit != null)
			{
				GameObject gameObject2 = _potHit.gameObject;
				bool active4 = look == PotLook.Normal;
				gameObject2.SetActive(active4);
			}
			if (_background != null && lobbyBackgroundNoTree != null)
			{
				Sprite sprite = ((look != PotLook.Gone) ? _backgroundNormal : lobbyBackgroundNoTree);
				_background.sprite = sprite;
			}
		}

		private unsafe void Update()
		{
			//IL_00b1: Expected VT, but got Ref
			//IL_00c5: Expected VT, but got Ref
			if (_sparkle != null)
			{
				GameObject gameObject = _sparkle.gameObject;
				if (gameObject.activeInHierarchy)
				{
					float unscaledTime = Time.unscaledTime;
					float num = unscaledTime * 6f;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
					RectTransform rectTransform = _sparkle.rectTransform;
					Vector3 vector = default;
					rectTransform.localScale = (Vector3)(&vector);
					_sparkle.color = (Color)(&vector);
				}
			}
		}

		private void OnLampClick()
		{
			//IL_0192: Expected Obj, but got I4
			//IL_01a8: Unknown result type (might be due to invalid IL or missing references)
			//IL_01ad: Expected I4, but got Unknown
			if (_lampBusy || Blocked())
			{
				return;
			}
			int num = Today();
			bool scold;
			if (s_lampScoldedDate != num)
			{
				PlayerData player = Player;
				if (player != null)
				{
					PlayerData player2 = Player;
					bool flag = player2._shopState == 2;
					scold = false;
					if (flag)
					{
						goto IL_01f5;
					}
				}
				float unscaledTime = Time.unscaledTime;
				float num2 = unscaledTime - _lampLastClick;
				if (num2 > 3f)
				{
					_lampCombo = 0;
				}
				float unscaledTime2 = Time.unscaledTime;
				int num3 = _lampCombo + 1;
				_lampLastClick = unscaledTime2;
				object obj = num3 - 3;
				int num4 = num3 ^ 3;
				int num5 = num3 ^ obj;
				int num6 = num4 & num5;
				bool flag2 = num6 < 0;
				bool flag3 = (nint)obj < 0;
				_lampCombo = num3;
				scold = flag3 == flag2;
				goto IL_01f5;
			}
			Say("Lobby/lamp_stop");
			return;
			IL_01f5:
			_003CFlicker_003Ed__52 obj2 = new _003CFlicker_003Ed__52(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			obj2.scold = scold;
			Coroutine coroutine = StartCoroutine(obj2);
		}

		[IteratorStateMachine(typeof(_003CFlicker_003Ed__52))]
		private IEnumerator Flicker(bool scold)
		{
			_003CFlicker_003Ed__52 obj = new _003CFlicker_003Ed__52(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.scold = scold;
			return obj;
		}

		private void LampScold()
		{
			//IL_004c: Expected Obj, but got I4
			//IL_0059: Unknown result type (might be due to invalid IL or missing references)
			//IL_005e: Expected Obj, but got Unknown
			//IL_0067: Unknown result type (might be due to invalid IL or missing references)
			//IL_006c: Expected Obj, but got Unknown
			//IL_0079: Unknown result type (might be due to invalid IL or missing references)
			//IL_007e: Expected I4, but got Unknown
			//IL_0101: Expected Obj, but got I
			//IL_012f: Expected Obj, but got I
			_lampCombo = 0;
			PlayerData player = Player;
			bool flag = player == null;
			int num = 0;
			if (!flag)
			{
				object obj = player.currentYear * 100;
				object obj2 = obj + player.currentMonth;
				object obj3 = obj2 * 100;
				num = obj3 + player.currentDay;
			}
			s_lampScoldedDate = num;
			DialogueTrigger dialogueTrigger = UnityEngine.Object.FindAnyObjectByType<DialogueTrigger>();
			if (dialogueTrigger != null)
			{
				UnityEngine.Object obj4 = ArinLobbyFlow.Instance;
				if (ArinLobbyFlow.Instance != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v150 @ rdi_v5 (UnityEngine.Object)+48]");
					if ((UnityEngine.Object)0 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v150 @ rdi_v5 (UnityEngine.Object)+48]");
						if (((GameObject)0).activeInHierarchy)
						{
							dialogueTrigger.Arin_LobbyTalk("Lobby/lamp_arin");
							return;
						}
					}
				}
			}
			if (dialogueTrigger != null && DanaHere)
			{
				dialogueTrigger.Dana_LobbyTalk("Lobby/lamp_dana");
			}
			else
			{
				Say("Lobby/lamp_self");
			}
		}

		private static int Today()
		{
			//IL_000e: Expected I4, but got Obj
			//IL_0049: Expected Obj, but got I
			//IL_0059: Unknown result type (might be due to invalid IL or missing references)
			//IL_005e: Expected Obj, but got Unknown
			//IL_0067: Unknown result type (might be due to invalid IL or missing references)
			//IL_006c: Expected Obj, but got Unknown
			//IL_007c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0081: Expected I4, but got Unknown
			int num = (int)Player;
			if (num == 0)
			{
				return num;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal1 @ rax_v3 (System.Int32)+18]");
			object obj = (nint)0 * (nint)100;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal1 @ rax_v3 (System.Int32)+1C]");
			object obj2 = obj + 0;
			object obj3 = obj2 * 100;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [returnVal1 @ rax_v3 (System.Int32)+20]");
			return obj3 + 0;
		}

		private void OnPotClick()
		{
			if (_potBusy || Blocked())
			{
				return;
			}
			if (++_potClicks >= 3)
			{
				PlayerData player = Player;
				if (player != null && !player.lobbyPotBrokenOnce && DanaHere)
				{
					Wobble();
					_003CBreak_003Ed__62 obj = new _003CBreak_003Ed__62(0);
					obj._003C_003E1__state = 0;
					obj._003C_003E4__this = this;
					obj.p = player;
					Coroutine coroutine = StartCoroutine(obj);
				}
				else
				{
					Say("Lobby/pot_leave_it");
				}
			}
			else
			{
				Wobble();
				Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 207 Invalid \"Jump target not found in method: 0x1804DC870\"");
			}
		}

		private void Wobble()
		{
			if (_wobble != null)
			{
				StopCoroutine(_wobble);
			}
			_003CWobbleRoutine_003Ed__61 obj = new _003CWobbleRoutine_003Ed__61(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			Coroutine wobble = StartCoroutine(obj);
			_wobble = wobble;
		}

		[IteratorStateMachine(typeof(_003CWobbleRoutine_003Ed__61))]
		private IEnumerator WobbleRoutine()
		{
			_003CWobbleRoutine_003Ed__61 obj = new _003CWobbleRoutine_003Ed__61(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CBreak_003Ed__62))]
		private IEnumerator Break(PlayerData p)
		{
			_003CBreak_003Ed__62 obj = new _003CBreak_003Ed__62(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.p = p;
			return obj;
		}

		private void PlaySound(AudioClip clip)
		{
			if (!(clip != null))
			{
				return;
			}
			DialogueTrigger dialogueTrigger = UnityEngine.Object.FindAnyObjectByType<DialogueTrigger>();
			AudioSource audioSource;
			if (dialogueTrigger != null)
			{
				AudioSource stageSESource = dialogueTrigger.StageSESource;
				audioSource = stageSESource;
			}
			else
			{
				audioSource = null;
			}
			if (audioSource == null)
			{
				AudioSource component = GetComponent<AudioSource>();
				bool flag = component == null;
				bool flag2 = !flag;
				audioSource = component;
				if (!flag2)
				{
					GameObject gameObject = base.gameObject;
					AudioSource audioSource2 = gameObject.AddComponent<AudioSource>();
					audioSource2.playOnAwake = false;
					audioSource = audioSource2;
				}
			}
			audioSource.PlayOneShot(clip);
		}

		private static void Say(string dialogue)
		{
			DialogueManager dialogueManager = UnityEngine.Object.FindAnyObjectByType<DialogueManager>();
			if (dialogueManager != null)
			{
				dialogueManager.OnDialogueLineStart = null;
				dialogueManager.OnDialogueEnd = null;
				dialogueManager.ShowDialogue(dialogue);
			}
		}

		private static bool Blocked()
		{
			//IL_0172: Expected I4, but got Obj
			DialogueManager dialogueManager = UnityEngine.Object.FindAnyObjectByType<DialogueManager>();
			if (dialogueManager != null)
			{
				if ((object)dialogueManager == null)
				{
					goto IL_0164;
				}
				if (dialogueManager.isDialogue)
				{
					goto IL_0079;
				}
			}
			UnityEngine.Object obj = FadeInOut.Instance;
			bool flag = FadeInOut.Instance != null;
			if (!flag)
			{
				return flag;
			}
			if ((object)FadeInOut.Instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v104 @ rbx_v3 (UnityEngine.Object)+3A]");
				if ((nint)0 == 0)
				{
					float blackAlpha = FadeInOut.Instance.BlackAlpha;
					bool flag2 = blackAlpha < 0.01f;
					float num = blackAlpha - 0.01f;
					bool flag3 = num == 0f;
					bool flag4 = !flag2;
					bool flag5 = !flag3;
					return flag5 & flag4;
				}
				goto IL_0079;
			}
			goto IL_0164;
			IL_0079:
			return true;
			IL_0164:
			NullReferenceException ex = new NullReferenceException();
			return (byte)(int)ex != 0;
		}

		private static Vector2 ToLocal(Vector2 pixel)
		{
			Vector2 result = default;
			return result;
		}

		private static RectTransform NewRect(string name, Transform parent)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00ab: Expected Obj, but got I
			//IL_00b3: Expected VT, but got Obj
			//IL_0123: Expected I, but got Obj
			//IL_012c: Expected Obj, but got I4
			//IL_013c: Expected VT, but got Obj
			//IL_016e: Expected I, but got Obj
			//IL_0177: Expected Obj, but got I4
			//IL_018d: Expected VT, but got Obj
			//IL_027e: Expected I, but got Obj
			//IL_0287: Expected Obj, but got I4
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v17 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v17 (Il2CppClass<System.Type[]>)+40]");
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
					goto IL_02ab;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				nint num2 = (nint)array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					num2 = (nint)array;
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
						num2 = (nint)array;
						obj3 = 0;
						text2 = (string)(object)typeof(RectTransform);
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag7)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							return (RectTransform)transform2;
						}
						goto IL_02ab;
					}
				}
			}
			throw new NullReferenceException();
			IL_02ab:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		private static GameObject CreateOutline(string name, Transform parent, Rect box, Vector2 parentPos, string sprite)
		{
			RectTransform rectTransform = NewRect(name, parent);
			if ((object)rectTransform != null)
			{
				Vector2 vector = default;
				rectTransform.anchoredPosition = vector;
				rectTransform.sizeDelta = vector;
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Image image = gameObject.AddComponent<Image>();
					string path = default;
					Sprite sprite2 = Resources.Load<Sprite>(path);
					if ((object)image != null)
					{
						image.sprite = sprite2;
						image.raycastTarget = false;
						GameObject gameObject2 = rectTransform.gameObject;
						if ((object)gameObject2 != null)
						{
							gameObject2.SetActive(value: false);
							return rectTransform.gameObject;
						}
					}
				}
			}
			return (GameObject)(object)new NullReferenceException();
		}

		private unsafe static RectTransform CreateHit(string name, Transform parent, Rect box, Vector2 parentPos, UnityAction onClick, GameObject outline)
		{
			//IL_00b3: Expected VT, but got Ref
			RectTransform rectTransform = NewRect(name, parent);
			if ((object)rectTransform != null)
			{
				Vector2 vector = default;
				rectTransform.anchoredPosition = vector;
				rectTransform.sizeDelta = vector;
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Image image = gameObject.AddComponent<Image>();
					if ((object)image != null)
					{
						object obj = default;
						image.color = (Color)(&obj);
						GameObject gameObject2 = rectTransform.gameObject;
						if ((object)gameObject2 != null)
						{
							Button button = gameObject2.AddComponent<Button>();
							if ((object)button != null)
							{
								button.transition = Selectable.Transition.None;
								if (button.onClick != null)
								{
									UnityAction call = default;
									button.onClick.AddListener(call);
									UnityEngine.Object obj2 = default;
									if (!(obj2 != null))
									{
										goto IL_01db;
									}
									GameObject gameObject3 = rectTransform.gameObject;
									if ((object)gameObject3 != null)
									{
										PropHover propHover = gameObject3.AddComponent<PropHover>();
										if ((object)propHover != null)
										{
											propHover.outline = (GameObject)obj2;
											goto IL_01db;
										}
									}
								}
							}
						}
					}
				}
			}
			return (RectTransform)(object)new NullReferenceException();
			IL_01db:
			return rectTransform;
		}

		static LobbyEasterEggs()
		{
			//IL_0025: Expected VT, but got I
			//IL_0036: Expected VT, but got I
			//IL_0044: Expected I, but got Obj
			//IL_005e: Expected VT, but got I4
			//IL_0075: Expected VT, but got I
			//IL_0013: Expected I4, but got I8
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45560]");
			LampBox = (Rect)0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45590]");
			PotBox = (Rect)0;
			nint num = (nint)typeof(LobbyEasterEggs);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v36 @ rax_v4 (Il2CppClass<WRMY.Lobby.LobbyEasterEggs>)+B8]");
			nint num2 = 0;
			PotBase = (Vector2)1150648320;
			_ = 1152729088;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45490]");
			SparkleBox = (Rect)0;
			FlickerSteps = new float[7] { 0.07f, 0.06f, 0.12f, 0.05f, 0.22f, 0.08f, 0.06f };
			s_lampScoldedDate = -1;
		}
	}
}

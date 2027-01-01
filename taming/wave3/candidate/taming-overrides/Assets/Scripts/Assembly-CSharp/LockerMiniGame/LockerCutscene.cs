using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace LockerMiniGame
{
	// Rebuilt override (tam11). All public members and nested state-machine
	// classes keep their original names because LockerHotspot, LockerEntryDoor
	// and LockerLobbyReturn reference LockerCutscene.State, _state,
	// SetVisible, _003COpenRoutine_003Ed__36, _003CCut1To2Routine_003Ed__42,
	// _003CEnterMinigameRoutine_003Ed__43 and _003CClearedRoutine_003Ed__45
	// directly.
	public class LockerCutscene : MonoBehaviour
	{
		public enum State
		{
			Hidden = 0,
			Busy = 1,
			Cut1 = 2,
			Cut2 = 3
		}

		[CompilerGenerated]
		public sealed class _003CClearedRoutine_003Ed__45 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			private string _003Cnext_003E5__2;

			private int _003Ci_003E5__3;

			private float _003Ct_003E5__4;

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
			public _003CClearedRoutine_003Ed__45(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				// HYPOTHESIS (tam11): the recovered MoveNext body for this state
				// machine is an indirect-jump stub only (switch on states 0..8
				// lost; no executable statements recovered). The sequence below
				// is reconstructed from the surviving state-machine locals
				// (next / i / t), the serialized LockerCutscene fields they pair
				// with (dressingRoomScene, DefaultDressingRoomScene, cut3, nuts,
				// nutSfx, nutInterval, gotInHold, doorClosed, doorCloseSfx,
				// doorCloseFade, endHold) and EaseOut().
				LockerCutscene owner = _003C_003E4__this;
				switch (_003C_003E1__state)
				{
				case 0:
					_003C_003E1__state = -1;
					owner._state = State.Busy;
					owner.ResetVisuals();
					owner.SetBlocked(true);
					if (owner.root != null)
					{
						owner.root.alpha = 1f;
					}
					ShowGroup(owner.cut3, true);
					_003Cnext_003E5__2 = (string.IsNullOrEmpty(owner.dressingRoomScene) ? "ChangingRoomMiniGame" : owner.dressingRoomScene);
					_003Ci_003E5__3 = 0;
					_003C_003E2__current = new WaitForSeconds(owner.gotInHold);
					_003C_003E1__state = 1;
					return true;
				case 1:
					_003C_003E1__state = -1;
					_003Ct_003E5__4 = 0f;
					_003C_003E2__current = null;
					_003C_003E1__state = 2;
					return true;
				case 2:
					_003C_003E1__state = -1;
					if (_003Ci_003E5__3 < owner.nuts.Length)
					{
						Image nut = owner.nuts[_003Ci_003E5__3];
						if (nut != null)
						{
							AudioClip clip = null;
							if (owner.nutSfx != null && owner.nutSfx.Length != 0)
							{
								clip = owner.nutSfx[Mathf.Min(_003Ci_003E5__3, owner.nutSfx.Length - 1)];
							}
							owner.Play(clip);
						}
						_003Ct_003E5__4 = 0f;
						_003C_003E1__state = 3;
						return MoveNutPop(owner, nut);
					}
					if (owner.doorClosed == null)
					{
						_003C_003E2__current = new WaitForSeconds(owner.endHold);
						_003C_003E1__state = 5;
						return true;
					}
					owner.doorClosed.gameObject.SetActive(true);
					owner.Play(owner.doorCloseSfx);
					_003Ct_003E5__4 = 0f;
					_003C_003E1__state = 4;
					return MoveDoorClose(owner);
				case 3:
					_003C_003E1__state = -1;
					if (MoveNutPop(owner, owner.nuts[_003Ci_003E5__3]))
					{
						return true;
					}
					_003Ci_003E5__3++;
					_003C_003E1__state = 2;
					_003C_003E2__current = null;
					return true;
				case 4:
					_003C_003E1__state = -1;
					if (MoveDoorClose(owner))
					{
						return true;
					}
					_003C_003E2__current = new WaitForSeconds(owner.endHold);
					_003C_003E1__state = 5;
					return true;
				case 5:
					_003C_003E1__state = -1;
					SceneManager.LoadScene(_003Cnext_003E5__2);
					return false;
				default:
					return false;
				}
			}

			private bool MoveNutPop(LockerCutscene owner, Image nut)
			{
				_003Ct_003E5__4 += Time.deltaTime / Mathf.Max(0.01f, owner.nutInterval);
				if (nut != null)
				{
					nut.transform.localScale = Vector3.one * EaseOut(_003Ct_003E5__4);
				}
				if (_003Ct_003E5__4 < 1f)
				{
					_003C_003E2__current = null;
					return true;
				}
				_003C_003E2__current = null;
				_003Ct_003E5__4 = 1f;
				return false;
			}

			private bool MoveDoorClose(LockerCutscene owner)
			{
				_003Ct_003E5__4 += Time.deltaTime / Mathf.Max(0.01f, owner.doorCloseFade);
				SetAlpha(owner.doorClosed, Mathf.Clamp01(_003Ct_003E5__4));
				if (_003Ct_003E5__4 < 1f)
				{
					_003C_003E2__current = null;
					return true;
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

		[CompilerGenerated]
		private sealed class _003CCloseRoutine_003Ed__39 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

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
			public _003CCloseRoutine_003Ed__39(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				LockerCutscene owner = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					owner._state = State.Busy;
					owner.SetBlocked(true);
					_003Ct_003E5__2 = 0f;
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 += Time.deltaTime / owner.openTime;
				}
				else
				{
					return false;
				}
				if (_003Ct_003E5__2 < 1f)
				{
					if (owner.root != null)
					{
						owner.root.alpha = 1f - _003Ct_003E5__2;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (owner.root != null)
				{
					owner.root.alpha = 0f;
					owner._state = State.Hidden;
					owner.gameObject.SetActive(false);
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

		[CompilerGenerated]
		public sealed class _003CCut1To2Routine_003Ed__42 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			private RectTransform _003Ct1_003E5__2;

			private RectTransform _003Ct2_003E5__3;

			private float _003Ct_003E5__4;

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
			public _003CCut1To2Routine_003Ed__42(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				LockerCutscene owner = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					owner._state = State.Busy;
					owner.SetBlocked(true);
					SetVisible(owner.locker1Hover, false);
					owner.Play(owner.doorOpenSfx);
					if (owner.cut1 != null)
					{
						_003Ct1_003E5__2 = (RectTransform)owner.cut1.transform;
					}
					if (owner.cut2 != null)
					{
						_003Ct2_003E5__3 = (RectTransform)owner.cut2.transform;
						owner.cut2.alpha = 0f;
						owner.cut2.gameObject.SetActive(true);
					}
					_003Ct_003E5__4 = 0f;
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__4 += Time.deltaTime / owner.cut1To2Time;
				}
				else
				{
					return false;
				}
				if (_003Ct_003E5__4 < 1f)
				{
					float e = EaseOut(_003Ct_003E5__4);
					float clamped = Mathf.Clamp01(e);
					if (owner.cut1 != null)
					{
						owner.cut1.alpha = 1f - e;
					}
					if (_003Ct1_003E5__2 != null)
					{
						_003Ct1_003E5__2.localScale = Vector3.one * (1f + 0.12f * clamped);
					}
					if (owner.cut2 != null)
					{
						owner.cut2.alpha = e;
					}
					if (_003Ct2_003E5__3 != null)
					{
						_003Ct2_003E5__3.localScale = Vector3.one * (1.06f - 0.06f * clamped);
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (owner.cut1 != null)
				{
					owner.cut1.alpha = 0f;
					owner.cut1.gameObject.SetActive(false);
				}
				if (_003Ct1_003E5__2 != null)
				{
					_003Ct1_003E5__2.localScale = Vector3.one;
				}
				if (owner.cut2 != null)
				{
					owner.cut2.alpha = 1f;
					owner.cut2.gameObject.SetActive(true);
				}
				if (_003Ct2_003E5__3 != null)
				{
					_003Ct2_003E5__3.localScale = Vector3.one;
				}
				owner.SetBlocked(false);
				owner._state = State.Cut2;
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

		[CompilerGenerated]
		public sealed class _003CEnterMinigameRoutine_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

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
			public _003CEnterMinigameRoutine_003Ed__43(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				LockerCutscene owner = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					owner._state = State.Busy;
					owner.SetBlocked(true);
					SetVisible(owner.ventHover, false);
					if (DataManager.instance != null && DataManager.instance.nowPlayer != null)
					{
						DataManager.instance.nowPlayer.lockerPlayCount++;
						DataManager.instance.nowPlayer.lockerPlayedDay = DataManager.instance.nowPlayer.daysSinceArinArrived;
					}
					_003C_003E2__current = owner.FadeTo(1f, owner.enterFadeTime);
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					SceneManager.LoadScene(owner.minigameScene);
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

		[CompilerGenerated]
		private sealed class _003CFadeTo_003Ed__48 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			public float target;

			public float time;

			private float _003Cstart_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003CFadeTo_003Ed__48(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				LockerCutscene owner = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (owner.fade == null)
					{
						return false;
					}
					_003Cstart_003E5__2 = owner.fade.color.a;
					_003Ct_003E5__3 = 0f;
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__3 += Time.deltaTime / Mathf.Max(0.01f, time);
				}
				else
				{
					return false;
				}
				if (_003Ct_003E5__3 < 1f)
				{
					float num = Mathf.Clamp01(_003Ct_003E5__3);
					owner.SetFade(_003Cstart_003E5__2 + (target - _003Cstart_003E5__2) * num);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				owner.SetFade(target);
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

		[CompilerGenerated]
		public sealed class _003COpenRoutine_003Ed__36 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public LockerCutscene _003C_003E4__this;

			private Vector2 _003Chome_003E5__2;

			private float _003Ct_003E5__3;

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
			public _003COpenRoutine_003Ed__36(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			// HYPOTHESIS (tam11): the recovered MoveNext for OpenRoutine (RVA 0x2122c4)
			// loses the Vector2 static load at IL_0431..IL_0455 and the call target
			// @1803B2060. The pop-in loop below (home = panel.anchoredPosition,
			// panel.anchoredPosition = home + Vector2.down * (popInOffset * num),
			// t += deltaTime / popInTime) is reconstructed from the surviving fields
			// and iterator states; it is not IL-proven. Defensive null guards are
			// safe deltas.
			private bool MoveNext()
			{
				LockerCutscene owner = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					owner._state = State.Busy;
					owner.ResetVisuals();
					owner.ApplyOutOfOrderSign();
					if (owner.cut1 != null)
					{
						owner.cut1.alpha = 1f;
						owner.cut1.gameObject.SetActive(true);
					}
					owner.SetBlocked(true);
					if (owner.root != null)
					{
						owner.root.alpha = 1f;
					}
					_003Chome_003E5__2 = owner.panel.anchoredPosition;
					_003Ct_003E5__3 = 0f;
				}
				else if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__3 += Time.deltaTime / Mathf.Max(0.01f, owner.popInTime);
				}
				else
				{
					return false;
				}
				if (_003Ct_003E5__3 < 1f)
				{
					float num = Mathf.Clamp01(1f - _003Ct_003E5__3);
					if (owner.panel != null)
					{
						owner.panel.anchoredPosition = _003Chome_003E5__2 + Vector2.down * (owner.popInOffset * num);
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (owner.panel != null)
				{
					owner.panel.anchoredPosition = _003Chome_003E5__2;
				}
				owner.SetBlocked(false);
				owner._state = State.Cut1;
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

		[Header("Scenes")]
		public string minigameScene = "LockerMiniGame";

		[Tooltip("Changing-room minigame scene loaded at the end of cut 3. Empty = ChangingRoomMiniGame")]
		public string dressingRoomScene = "";

		private const string DefaultDressingRoomScene = "ChangingRoomMiniGame";

		[Header("Timing (seconds)")]
		[Tooltip("Cut 1 pops in from below over this time")]
		public float popInTime = 0.5f;

		[Tooltip("How far below its place cut 1 starts (canvas units)")]
		public float popInOffset = 120f;

		[Tooltip("Fade-out time when the cut-scene is closed")]
		public float openTime = 0.25f;

		public float cut1To2Time = 0.4f;

		public float enterFadeTime = 0.5f;

		public float nutInterval = 0.5f;

		public float gotInHold = 2f;

		public float doorCloseFade = 1f;

		public float endHold = 1.5f;

		[Header("Sound (volume follows PlayerPrefs SE)")]
		public AudioClip doorOpenSfx;

		[Tooltip("One clip per nut, or a single clip reused for all four")]
		public AudioClip[] nutSfx;

		public AudioClip doorCloseSfx;

		[Header("References (filled by the hook-up tool)")]
		public CanvasGroup root;

		public RectTransform panel;

		public CanvasGroup cut1;

		public CanvasGroup cut2;

		public CanvasGroup cut3;

		public Image locker1Hover;

		public Image ventHover;

		public Image[] nuts;

		public Image doorClosed;

		public Image outOfOrder;

		[Tooltip("Out-of-order sign per language: 0 JP, 1 EN, 2 KR, 3 TW, 4 CN")]
		public Sprite[] outOfOrderByLanguage;

		public GameObject inputBlocker;

		public Image fade;

		public State _state;

		private AudioSource _audio;

		public bool IsOpen
		{
			get
			{
				return _state != State.Hidden;
			}
		}

		private void Awake()
		{
			_audio = base.gameObject.AddComponent<AudioSource>();
			_audio.playOnAwake = false;
			_audio.spatialBlend = 0f;
			_audio.volume = PlayerPrefs.GetFloat("SE", 0.5f);
		}

		private void Update()
		{
			if ((_state == State.Cut1 || _state == State.Cut2) && PointerInput.RightPressedThisFrame)
			{
				Close();
			}
		}

		public void Open()
		{
			if (_state == State.Hidden)
			{
				base.gameObject.SetActive(true);
				StopAllCoroutines();
				StartCoroutine(OpenRoutine());
			}
		}

		[IteratorStateMachine(typeof(_003COpenRoutine_003Ed__36))]
		private IEnumerator OpenRoutine()
		{
			_003COpenRoutine_003Ed__36 obj = new _003COpenRoutine_003Ed__36(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		private void ApplyOutOfOrderSign()
		{
			if (outOfOrder == null)
			{
				return;
			}
			int num = PlayerPrefs.GetInt("Language", 0);
			Sprite sprite = null;
			if (outOfOrderByLanguage != null && num >= 0 && num < outOfOrderByLanguage.Length)
			{
				sprite = outOfOrderByLanguage[num];
			}
			if (sprite == null && outOfOrderByLanguage != null && outOfOrderByLanguage.Length > 1)
			{
				sprite = outOfOrderByLanguage[1];
			}
			outOfOrder.sprite = sprite;
			outOfOrder.gameObject.SetActive(sprite != null);
		}

		public void Close()
		{
			if (_state == State.Cut1 || _state == State.Cut2)
			{
				StopAllCoroutines();
				StartCoroutine(CloseRoutine());
			}
		}

		[IteratorStateMachine(typeof(_003CCloseRoutine_003Ed__39))]
		private IEnumerator CloseRoutine()
		{
			_003CCloseRoutine_003Ed__39 obj = new _003CCloseRoutine_003Ed__39(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		public void OnHotspotHover(LockerHotspotKind kind, bool enter)
		{
			switch (kind)
			{
			case LockerHotspotKind.Locker1:
				if (!enter)
				{
					SetVisible(locker1Hover, false);
				}
				else
				{
					SetVisible(locker1Hover, _state == State.Cut1);
				}
				break;
			case LockerHotspotKind.Vent:
				if (!enter)
				{
					SetVisible(ventHover, false);
				}
				else
				{
					SetVisible(ventHover, _state == State.Cut2);
				}
				break;
			}
		}

		public void OnHotspotClick(LockerHotspotKind kind)
		{
			if (kind == LockerHotspotKind.Outside)
			{
				Close();
				return;
			}
			if (kind == LockerHotspotKind.Vent)
			{
				if (_state != State.Cut2)
				{
					return;
				}
				StopAllCoroutines();
				StartCoroutine(EnterMinigameRoutine());
				return;
			}
			if (_state != State.Cut1)
			{
				return;
			}
			StopAllCoroutines();
			StartCoroutine(Cut1To2Routine());
		}

		[IteratorStateMachine(typeof(_003CCut1To2Routine_003Ed__42))]
		private IEnumerator Cut1To2Routine()
		{
			_003CCut1To2Routine_003Ed__42 obj = new _003CCut1To2Routine_003Ed__42(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		[IteratorStateMachine(typeof(_003CEnterMinigameRoutine_003Ed__43))]
		private IEnumerator EnterMinigameRoutine()
		{
			_003CEnterMinigameRoutine_003Ed__43 obj = new _003CEnterMinigameRoutine_003Ed__43(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		public void PlayClearedSequence()
		{
			base.gameObject.SetActive(true);
			StopAllCoroutines();
			StartCoroutine(ClearedRoutine());
		}

		[IteratorStateMachine(typeof(_003CClearedRoutine_003Ed__45))]
		private IEnumerator ClearedRoutine()
		{
			_003CClearedRoutine_003Ed__45 obj = new _003CClearedRoutine_003Ed__45(0);
			obj._003C_003E4__this = this;
			return obj;
		}

		private void ResetVisuals()
		{
			if (cut1 != null)
			{
				cut1.alpha = 0f;
				cut1.gameObject.SetActive(false);
			}
			if (cut2 != null)
			{
				cut2.alpha = 0f;
				cut2.gameObject.SetActive(false);
			}
			if (cut3 != null)
			{
				cut3.alpha = 0f;
				cut3.gameObject.SetActive(false);
			}
			if (cut1 != null)
			{
				cut1.transform.localScale = Vector3.one;
			}
			if (cut2 != null)
			{
				cut2.transform.localScale = Vector3.one;
			}
			SetVisible(locker1Hover, false);
			SetVisible(ventHover, false);
			Image[] array = nuts;
			for (int i = 0; i < array.Length; i++)
			{
				if (array[i] != null)
				{
					array[i].transform.localScale = Vector3.zero;
				}
			}
			if (doorClosed != null)
			{
				SetAlpha(doorClosed, 0f);
				doorClosed.gameObject.SetActive(false);
			}
			SetFade(0f);
			if (panel != null)
			{
				panel.anchoredPosition = Vector2.zero;
			}
			if (root != null)
			{
				root.alpha = 0f;
			}
		}

		private void SetBlocked(bool blocked)
		{
			if (inputBlocker != null)
			{
				inputBlocker.SetActive(blocked);
			}
		}

		private IEnumerator FadeTo(float target, float time)
		{
			_003CFadeTo_003Ed__48 obj = new _003CFadeTo_003Ed__48(0);
			obj._003C_003E4__this = this;
			obj.target = target;
			obj.time = time;
			return obj;
		}

		private void SetFade(float a)
		{
			if (fade != null)
			{
				SetAlpha(fade, a);
				fade.raycastTarget = a > 0.01f;
			}
		}

		private void Play(AudioClip clip)
		{
			if (clip != null && _audio != null)
			{
				_audio.PlayOneShot(clip);
			}
		}

		private static void ShowGroup(CanvasGroup g, bool on)
		{
			if (g != null)
			{
				g.alpha = (on ? 1f : 0f);
				g.gameObject.SetActive(on);
			}
		}

		public static void SetVisible(Image img, bool on)
		{
			if (img != null)
			{
				SetAlpha(img, on ? 1f : 0f);
			}
		}

		private static void SetAlpha(Graphic g, float a)
		{
			Color color = g.color;
			color.a = a;
			g.color = color;
		}

		private static float EaseOut(float t)
		{
			t = Mathf.Clamp01(t);
			float num = 1f - t;
			return 1f - num * num;
		}

		public LockerCutscene()
		{
			nutSfx = new AudioClip[0];
			nuts = new Image[4];
			outOfOrderByLanguage = new Sprite[5];
		}
	}
}

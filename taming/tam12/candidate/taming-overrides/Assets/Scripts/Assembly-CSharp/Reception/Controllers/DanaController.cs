using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using DG.Tweening;
using Reception.Data;
using Reception.Utils;
using UnityEngine;

namespace Reception.Controllers
{
	public class DanaController : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003COutfitFadeRoutine_003Ed__59 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public SpriteRenderer[] renderers;

			public DanaController _003C_003E4__this;

			public float to;

			public GameObject go;

			public bool deactivateAtEnd;

			private float _003Cfrom_003E5__2;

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
			public _003COutfitFadeRoutine_003Ed__59(int _003C_003E1__state)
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
					if (renderers.Length != 0 && renderers[0] != null)
					{
						_003Cfrom_003E5__2 = renderers[0].color.a;
					}
					else
					{
						_003Cfrom_003E5__2 = 1f;
					}
					_003Ct_003E5__3 = 0f;
				}
				else if (_003C_003E1__state != 1)
				{
					return false;
				}
				else
				{
					_003C_003E1__state = -1;
				}
				while (_003Ct_003E5__3 < 0.25f)
				{
					_003Ct_003E5__3 += Time.deltaTime;
					float num = Mathf.Clamp01(_003Ct_003E5__3 * 4f);
					_003C_003E4__this.SetOutfitFadeAlpha(renderers, (to - _003Cfrom_003E5__2) * num + _003Cfrom_003E5__2);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_003C_003E4__this.SetOutfitFadeAlpha(renderers, to);
				_003C_003E4__this.outfitFadeRoutines.Remove(go);
				if (deactivateAtEnd)
				{
					go.SetActive(false);
					_003C_003E4__this.SetOutfitFadeAlpha(renderers, 1f);
				}
				_003C_003E1__state = -1;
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
		public sealed class _003CTemporaryExpressionCoroutine_003Ed__44 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public DanaController _003C_003E4__this;

			public ExpressionTokens tokens;

			public float duration;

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
			public _003CTemporaryExpressionCoroutine_003Ed__44(int _003C_003E1__state)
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
					_003C_003E4__this.IsTemporaryExpressionActive = true;
					_003C_003E4__this.ApplyTokens(tokens);
					_003C_003E2__current = new WaitForSeconds(duration);
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					_003C_003E1__state = -1;
					_003C_003E4__this.IsTemporaryExpressionActive = false;
					_003C_003E4__this.temporaryExpressionCoroutine = null;
					GameStateManager manager = GameStateManager.Instance;
					if (manager != null && manager.State != null)
					{
						ExpressionTokens? resolved = ExpressionResolver.ResolveCurrent(manager.State);
						if (resolved.HasValue)
						{
							_003C_003E4__this.ApplyTokens(resolved.Value);
						}
					}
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

		private BlinkLoop blinkLoop;

		private bool autoBlinkEnabled;

		private string autoBlinkName = "Close";

		private float autoMinInterval = 3f;

		private float autoMaxInterval = 5f;

		private float autoBlinkDuration = 0.12f;

		private HashSet<string> autoBlinkSuppressOn;

		private List<string> poseNames;

		public Coroutine temporaryExpressionCoroutine;

		public ExpressionTokens currentTemporaryTokens;

		private const float PoseBouncePx = 8f;

		private const float PoseBounceDuration = 0.35f;

		private Tween poseBounceTween;

		private const float OutfitFadeDuration = 0.25f;

		private readonly Dictionary<GameObject, Coroutine> outfitFadeRoutines;

		public DanaPoseState State { get; private set; }

		public bool IsTemporaryExpressionActive { get; private set; }

		private void Awake()
		{
			CollectPoseNames();
		}

		private void CollectPoseNames()
		{
			poseNames.Clear();
			for (int i = 0; i < transform.childCount; i++)
			{
				poseNames.Add(transform.GetChild(i).name);
			}
			UnityEngine.Debug.Log($"[DanaController] {poseNames.Count}個のポーズ登録: {string.Join(", ", poseNames)}");
		}

		public List<string> GetPoseNames()
		{
			return new List<string>(poseNames);
		}

		public void SetPose(string poseName)
		{
			if (blinkLoop != null)
			{
				blinkLoop.Stop();
			}
			GameObject pose = GameObjectUtils.FindDirectChild(transform, poseName);
			if (pose != null)
			{
				GameObjectUtils.ActivateOnlyChild(transform, poseName);
				State = AnalyzePose(poseName, pose);
				if (State != null)
				{
					if (State.armSlot != null)
					{
						State.armSlot.DetectCurrent();
					}
					if (State.outfitSlot != null)
					{
						State.outfitSlot.DetectCurrent();
					}
					if (State.headSlot != null)
					{
						State.headSlot.DetectCurrent();
						AnalyzeCurrentHead();
					}
				}
				ApplyAutoBlinking();
			}
			else
			{
				UnityEngine.Debug.LogWarning("[DanaController] Pose '" + poseName + "' not found");
			}
		}

		private DanaPoseState AnalyzePose(string poseName, GameObject poseRoot)
		{
			DanaPoseState state = new DanaPoseState();
			state.poseName = poseName;
			state.poseRoot = poseRoot;
			if (poseRoot != null)
			{
				GameObject arm = GameObjectUtils.FindDirectChildStartsWith(poseRoot.transform, "Arm");
				if (arm != null)
				{
					if (arm.transform.childCount != 0)
					{
						state.armIsSingle = false;
						state.armSlot = new SingleSlot(arm.transform);
					}
					else
					{
						state.armIsSingle = true;
						state.armSingle = arm;
					}
				}
				GameObject spermOnDress = GameObjectUtils.FindDirectChildStartsWith(poseRoot.transform, "Sperm_on_dress");
				if (spermOnDress != null)
				{
					state.spermOnDress = new MultiToggle(spermOnDress.transform);
				}
				GameObject outfit = GameObjectUtils.FindDirectChildStartsWith(poseRoot.transform, "Outfit");
				if (outfit != null)
				{
					GameObject outfit1 = GameObjectUtils.FindDirectChildStartsWith(outfit.transform, "Outfit1");
					if (outfit1 != null)
					{
						state.outfitSlot = new SingleSlot(outfit1.transform, allowEmpty: true);
					}
				}
				GameObject attachments = GameObjectUtils.FindDirectChildStartsWith(poseRoot.transform, "Attachments");
				if (attachments != null)
				{
					state.attachments = new MultiToggle(attachments.transform);
				}
				state.body = GameObjectUtils.FindDirectChildStartsWith(poseRoot.transform, "Body");
				GameObject head = GameObjectUtils.FindDirectChildStartsWith(poseRoot.transform, "Head");
				if (head != null)
				{
					state.headSlot = new SingleSlot(head.transform);
				}
			}
			return state;
		}

		private void DetectCurrentSlotStates()
		{
			if (State != null)
			{
				if (State.armSlot != null)
				{
					State.armSlot.DetectCurrent();
				}
				if (State.outfitSlot != null)
				{
					State.outfitSlot.DetectCurrent();
				}
				if (State.headSlot != null)
				{
					State.headSlot.DetectCurrent();
					AnalyzeCurrentHead();
				}
			}
		}

		private void AnalyzeCurrentHead()
		{
			State.eyebrowSlot = null;
			State.eyeSlot = null;
			State.mouthSlot = null;
			State.blushSlot = null;
			if (State.headSlot == null)
			{
				return;
			}
			SingleSlot headSlot = State.headSlot;
			if (string.IsNullOrEmpty(headSlot.CurrentName))
			{
				return;
			}
			GameObject head = GameObjectUtils.FindDirectChildStartsWith(headSlot.parent, headSlot.CurrentName);
			if (head == null)
			{
				return;
			}
			GameObject face = GameObjectUtils.FindDirectChildStartsWith(head.transform, "Face");
			if (face == null)
			{
				GameObject blush = GameObjectUtils.FindDirectChildStartsWith(head.transform, "Blush");
				if (blush == null)
				{
					return;
				}
				State.blushSlot = new SingleSlot(blush.transform, allowEmpty: true);
			}
			else
			{
				GameObject eyebrow = GameObjectUtils.FindDirectChildStartsWith(face.transform, "Eyebrow");
				GameObject eye = GameObjectUtils.FindDirectChildStartsWith(face.transform, "Eye");
				GameObject mouth = GameObjectUtils.FindDirectChildStartsWith(face.transform, "Mouth");
				GameObject blush2 = GameObjectUtils.FindDirectChildStartsWith(face.transform, "Blush");
				if (eyebrow != null)
				{
					State.eyebrowSlot = new SingleSlot(eyebrow.transform);
					State.eyebrowSlot.DetectCurrent();
				}
				if (eye != null)
				{
					State.eyeSlot = new SingleSlot(eye.transform);
					State.eyeSlot.DetectCurrent();
				}
				if (mouth != null)
				{
					State.mouthSlot = new SingleSlot(mouth.transform);
					State.mouthSlot.DetectCurrent();
				}
				if (blush2 == null)
				{
					return;
				}
				State.blushSlot = new SingleSlot(blush2.transform, allowEmpty: true).WithExclude("D");
			}
			State.blushSlot.DetectCurrent();
		}

		public void EnableAutoBlinking(string blinkName = "Close", float minInterval = 3f, float maxInterval = 5f, float blinkDuration = 0.12f, params string[] suppressOn)
		{
			autoBlinkEnabled = true;
			autoBlinkName = blinkName;
			autoMinInterval = minInterval;
			autoMaxInterval = maxInterval;
			autoBlinkDuration = blinkDuration;
			autoBlinkSuppressOn.Clear();
			if (suppressOn != null)
			{
				foreach (string item in suppressOn)
				{
					autoBlinkSuppressOn.Add(item);
				}
			}
			ApplyAutoBlinking();
		}

		public void DisableAutoBlinking()
		{
			autoBlinkEnabled = false;
			if (blinkLoop != null)
			{
				blinkLoop.Stop();
			}
		}

		private void ApplyAutoBlinking()
		{
			if (!autoBlinkEnabled)
			{
				return;
			}
			if (State != null && State.eyeSlot != null && !string.IsNullOrEmpty(State.eyeSlot.CurrentName))
			{
				if (blinkLoop == null)
				{
					blinkLoop = new BlinkLoop(this);
				}
				blinkLoop.SuppressOn.Clear();
				foreach (string item in autoBlinkSuppressOn)
				{
					blinkLoop.SuppressOn.Add(item);
				}
				blinkLoop.Start(State.eyeSlot, State.eyeSlot.CurrentName, autoBlinkName, autoMinInterval, autoMaxInterval, autoBlinkDuration);
				return;
			}
			if (blinkLoop != null)
			{
				blinkLoop.Stop();
			}
		}

		public void SetArm(string name)
		{
			if (State != null && State.armSlot != null)
			{
				State.armSlot.Set(name);
			}
			else
			{
				UnityEngine.Debug.LogWarning("[DanaController] No Arms slot for current pose.(single image)");
			}
		}

		public void SetOutfit(string name)
		{
			if (State != null && State.outfitSlot != null)
			{
				State.outfitSlot.Set(name);
			}
		}

		public void ToggleSperm(string name, bool active)
		{
			if (State != null && State.spermOnDress != null)
			{
				State.spermOnDress.Set(name, active);
			}
		}

		public void ToggleAttachment(string name, bool active)
		{
			if (State != null && State.attachments != null)
			{
				State.attachments.Set(name, active);
			}
		}

		public void SetHead(string name)
		{
			if (State == null || State.headSlot == null)
			{
				return;
			}
			string resolved = name;
			if (!string.IsNullOrEmpty(name) && !HeadSlotHas(name))
			{
				resolved = "Head3";
			}
			SingleSlot previousHead = State.headSlot;
			if (blinkLoop != null)
			{
				if (blinkLoop.IsRunning && State.eyeSlot != null)
				{
					blinkLoop.StopAndRestoreNormal(State.eyeSlot);
				}
				else
				{
					blinkLoop.Stop();
				}
			}
			State.headSlot.Set(resolved);
			AnalyzeCurrentHead();
			if (!string.IsNullOrEmpty(previousHead.CurrentName) && previousHead.CurrentName != State.headSlot.CurrentName)
			{
				GameStateManager manager = GameStateManager.Instance;
				if (manager != null && manager.State != null && State.blushSlot != null)
				{
					if (!manager.State.isAfterOrgasm)
					{
						ApplyBlushForCurrentOrgasm(manager.State.orgasm);
					}
					else
					{
						State.blushSlot.Set("2");
					}
				}
			}
			ApplyAutoBlinking();
		}

		private bool HeadSlotHas(string name)
		{
			if (State != null && State.headSlot != null)
			{
				List<string> allNames = State.headSlot.GetAllNames();
				foreach (string actual in allNames)
				{
					if (SingleSlot.NameMatches(actual, name))
					{
						return true;
					}
				}
			}
			return false;
		}

		public bool HasHead(string name)
		{
			return HeadSlotHas(name);
		}

		public void SetEyebrow(string name)
		{
			if (State != null && State.eyebrowSlot != null)
			{
				State.eyebrowSlot.Set(name);
			}
		}

		public void SetEye(string name)
		{
			if (State != null && State.eyeSlot != null)
			{
				State.eyeSlot.Set(name);
			}
			if (blinkLoop != null && blinkLoop.IsRunning)
			{
				blinkLoop.NormalName = name;
			}
		}

		public void SetMouth(string name)
		{
			if (State != null && State.mouthSlot != null)
			{
				State.mouthSlot.Set(name);
			}
		}

		public void SetBlush(string name)
		{
			if (State != null && State.blushSlot != null)
			{
				State.blushSlot.Set(name);
			}
		}

		public void ClearBlush()
		{
			if (State != null && State.blushSlot != null)
			{
				State.blushSlot.Clear();
			}
		}

		public void SetD(bool active)
		{
			Transform parent = null;
			if (State != null && State.blushSlot != null)
			{
				parent = State.blushSlot.parent;
			}
			if (parent == null)
			{
				return;
			}
			for (int i = 0; i < parent.childCount; i++)
			{
				Transform child = parent.GetChild(i);
				if (SingleSlot.NameMatches(child.name, "D"))
				{
					child.gameObject.SetActive(active);
					break;
				}
			}
		}

		public void ApplyTokens(ExpressionTokens tokens)
		{
			if (!string.IsNullOrEmpty(tokens.head))
			{
				SetHead(tokens.head);
			}
			if (!string.IsNullOrEmpty(tokens.eyebrow) && State != null && State.eyebrowSlot != null)
			{
				State.eyebrowSlot.Set(tokens.eyebrow);
			}
			if (!string.IsNullOrEmpty(tokens.eye))
			{
				SetEye(tokens.eye);
			}
			if (!string.IsNullOrEmpty(tokens.mouth) && State != null && State.mouthSlot != null)
			{
				State.mouthSlot.Set(tokens.mouth);
			}
			if (!string.IsNullOrEmpty(tokens.blush) && State != null && State.blushSlot != null)
			{
				State.blushSlot.Set(tokens.blush);
			}
			SetD(!string.IsNullOrEmpty(tokens.despise));
		}

		public void SetTemporaryExpression(ExpressionTokens tokens, float duration)
		{
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null && manager.State != null && (manager.State.isAfterOrgasm || manager.State.vibeMeltdown))
			{
				return;
			}
			if (temporaryExpressionCoroutine != null)
			{
				StopCoroutine(temporaryExpressionCoroutine);
			}
			currentTemporaryTokens = tokens;
			temporaryExpressionCoroutine = StartCoroutine(TemporaryExpressionCoroutine(tokens, duration));
		}

		public void ClearTemporaryExpression()
		{
			if (temporaryExpressionCoroutine != null)
			{
				StopCoroutine(temporaryExpressionCoroutine);
				temporaryExpressionCoroutine = null;
			}
			IsTemporaryExpressionActive = false;
			ApplyResolvedExpression();
		}

		[IteratorStateMachine(typeof(_003CTemporaryExpressionCoroutine_003Ed__44))]
		private IEnumerator TemporaryExpressionCoroutine(ExpressionTokens tokens, float duration)
		{
			return new _003CTemporaryExpressionCoroutine_003Ed__44(0)
			{
				_003C_003E4__this = this,
				tokens = tokens,
				duration = duration
			};
		}

		public void ApplyResolvedExpression()
		{
			if (IsTemporaryExpressionActive)
			{
				return;
			}
			GameStateManager manager = GameStateManager.Instance;
			if (manager == null || manager.State == null)
			{
				return;
			}
			GameState state = manager.State;
			ExpressionTokens? resolved = ExpressionResolver.ResolveCurrent(state);
			if (resolved.HasValue)
			{
				ApplyTokens(resolved.Value);
			}
			if (!state.isAfterOrgasm)
			{
				ApplyBlushForCurrentOrgasm(state.orgasm);
				return;
			}
			if (State != null && State.blushSlot != null)
			{
				State.blushSlot.Set("2");
			}
		}

		private void ApplyBlushForCurrentOrgasm(float orgasm)
		{
			if (State == null || State.blushSlot == null)
			{
				return;
			}
			if (!(30f < orgasm))
			{
				State.blushSlot.Clear();
				return;
			}
			string name = ((!(55f < orgasm)) ? 1 : ((!(85f < orgasm)) ? 2 : 3)).ToString();
			State.blushSlot.Set(name);
		}

		public void SetPoseClean(string poseName)
		{
			SetPose(poseName);
			if (State == null)
			{
				return;
			}
			if (State.attachments != null)
			{
				State.attachments.SetAll(false);
			}
			if (State.spermOnDress != null)
			{
				State.spermOnDress.SetAll(false);
			}
			if (State.headSlot != null)
			{
				List<string> allNames = State.headSlot.GetAllNames();
				string head = FindFirstMatch(allNames, "Head1");
				if (head == null)
				{
					head = FindFirstMatch(allNames, "Head2");
				}
				if (head == null)
				{
					head = FindFirstMatch(allNames, "Head3");
				}
				if (head == null && allNames.Count > 0)
				{
					head = allNames[0];
				}
				if (head != null)
				{
					SetHead(head);
				}
			}
			if (State.blushSlot != null)
			{
				State.blushSlot.Clear();
				SetD(false);
			}
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null && manager.State != null)
			{
				if (!IsTemporaryExpressionActive)
				{
					ApplyResolvedExpression();
				}
				else
				{
					ApplyTokens(currentTemporaryTokens);
				}
				return;
			}
			if (State.eyebrowSlot != null)
			{
				State.eyebrowSlot.Set("1");
			}
			if (State.eyeSlot != null)
			{
				SetEye("1-1");
			}
			if (State.mouthSlot != null)
			{
				List<string> allNames2 = State.mouthSlot.GetAllNames();
				string mouth = FindFirstMatch(allNames2, "1a");
				if (mouth == null)
				{
					mouth = FindFirstMatch(allNames2, "1");
				}
				if (mouth != null && State != null && State.mouthSlot != null)
				{
					State.mouthSlot.Set(mouth);
				}
			}
		}

		private static string FindFirstMatch(List<string> names, string target)
		{
			foreach (string actual in names)
			{
				if (SingleSlot.NameMatches(actual, target))
				{
					return target;
				}
			}
			return null;
		}

		public void PlayPoseBounceEffect()
		{
			if (poseBounceTween != null)
			{
				poseBounceTween.Kill(true);
			}
			poseBounceTween = transform.DOPunchPosition(new Vector3(0f, PoseBouncePx, 0f), PoseBounceDuration, 2, 1f, false);
		}

		public void SetOutfitFaded(string name)
		{
			DanaPoseState state = State;
			if (state != null && state.outfitSlot != null && state.outfitSlot.parent != null)
			{
				SingleSlot outfitSlot = state.outfitSlot;
				List<GameObject> activeBefore = new List<GameObject>();
				for (int i = 0; i < outfitSlot.parent.childCount; i++)
				{
					GameObject item = outfitSlot.parent.GetChild(i).gameObject;
					if (item.activeSelf)
					{
						activeBefore.Add(item);
					}
				}
				if (!string.IsNullOrEmpty(name))
				{
					outfitSlot.Set(name);
				}
				else
				{
					outfitSlot.Clear();
				}
				bool anyFadeIn = false;
				for (int j = 0; j < outfitSlot.parent.childCount; j++)
				{
					GameObject item2 = outfitSlot.parent.GetChild(j).gameObject;
					if (item2.activeSelf && !activeBefore.Contains(item2))
					{
						BeginOutfitFadeIn(item2);
						anyFadeIn = true;
					}
				}
				foreach (GameObject item3 in activeBefore)
				{
					if (!item3.activeSelf)
					{
						item3.SetActive(true);
						if (string.IsNullOrEmpty(name) || anyFadeIn)
						{
							BeginOutfitFadeOutThenDeactivate(item3);
						}
					}
				}
				return;
			}
			if (!string.IsNullOrEmpty(name))
			{
				if (State != null && State.outfitSlot != null)
				{
					State.outfitSlot.Set(name);
				}
			}
			else if (State != null && State.outfitSlot != null)
			{
				State.outfitSlot.Clear();
			}
		}

		private void BeginOutfitFadeIn(GameObject go)
		{
			if (go != null)
			{
				CancelOutfitFade(go);
				SpriteRenderer[] renderers = go.GetComponentsInChildren<SpriteRenderer>(true);
				SetOutfitFadeAlpha(renderers, 0f);
				outfitFadeRoutines[go] = StartCoroutine(OutfitFadeRoutine(go, renderers, 1f, false));
			}
		}

		private void BeginOutfitFadeOutThenDeactivate(GameObject go)
		{
			if (go != null)
			{
				CancelOutfitFade(go);
				SpriteRenderer[] renderers = go.GetComponentsInChildren<SpriteRenderer>(true);
				outfitFadeRoutines[go] = StartCoroutine(OutfitFadeRoutine(go, renderers, 0f, true));
			}
		}

		private void CancelOutfitFade(GameObject go)
		{
			if (outfitFadeRoutines.TryGetValue(go, out Coroutine routine))
			{
				if (routine != null)
				{
					StopCoroutine(routine);
				}
				outfitFadeRoutines.Remove(go);
			}
		}

		[IteratorStateMachine(typeof(_003COutfitFadeRoutine_003Ed__59))]
		private IEnumerator OutfitFadeRoutine(GameObject go, SpriteRenderer[] renderers, float to, bool deactivateAtEnd)
		{
			return new _003COutfitFadeRoutine_003Ed__59(0)
			{
				_003C_003E4__this = this,
				go = go,
				renderers = renderers,
				to = to,
				deactivateAtEnd = deactivateAtEnd
			};
		}

		private void SetOutfitFadeAlpha(SpriteRenderer[] renderers, float a)
		{
			for (int i = 0; i < renderers.Length; i++)
			{
				if (renderers[i] != null)
				{
					Color color = renderers[i].color;
					color.a = a;
					renderers[i].color = color;
				}
			}
		}

		public void SetPoseKeepAttachments(string poseName)
		{
			SetPose(poseName);
			if (State == null)
			{
				return;
			}
			if (State.headSlot != null)
			{
				List<string> allNames = State.headSlot.GetAllNames();
				string head = FindFirstMatch(allNames, "Head1");
				if (head == null)
				{
					head = FindFirstMatch(allNames, "Head2");
				}
				if (head == null)
				{
					head = FindFirstMatch(allNames, "Head3");
				}
				if (head == null && allNames.Count > 0)
				{
					head = allNames[0];
				}
				if (head != null)
				{
					SetHead(head);
				}
			}
			if (State.blushSlot != null)
			{
				State.blushSlot.Clear();
				SetD(false);
			}
			GameStateManager manager = GameStateManager.Instance;
			if (manager != null && manager.State != null)
			{
				if (!IsTemporaryExpressionActive)
				{
					ApplyResolvedExpression();
				}
				else
				{
					ApplyTokens(currentTemporaryTokens);
				}
			}
			else
			{
				if (State.eyebrowSlot != null)
				{
					State.eyebrowSlot.Set("1");
				}
				if (State.eyeSlot != null)
				{
					SetEye("1-1");
				}
				if (State.mouthSlot != null)
				{
					List<string> allNames2 = State.mouthSlot.GetAllNames();
					string mouth = FindFirstMatch(allNames2, "1a");
					if (mouth == null)
					{
						mouth = FindFirstMatch(allNames2, "1");
					}
					if (mouth != null && State != null && State.mouthSlot != null)
					{
						State.mouthSlot.Set(mouth);
					}
				}
			}
			if (State.attachments != null)
			{
				State.attachments.SetAll(false);
			}
			if (State.spermOnDress != null)
			{
				State.spermOnDress.SetAll(false);
			}
			ApplyAttachmentsFromGameState();
			if (ReceptionSfxManager.Instance != null)
			{
				ReceptionSfxManager.Instance.PlayPoseChangeChair();
			}
			if (poseBounceTween != null)
			{
				poseBounceTween.Kill(true);
			}
			poseBounceTween = transform.DOPunchPosition(new Vector3(0f, PoseBouncePx, 0f), PoseBounceDuration, 2, 1f, false);
		}

		private void ApplyAttachmentsFromGameState()
		{
			GameStateManager manager = GameStateManager.Instance;
			if (manager == null || manager.State == null || State == null)
			{
				return;
			}
			GameState gameState = manager.State;
			if (State.attachments != null)
			{
				if (gameState.dildoAttached)
				{
					State.attachments.Set((gameState.currentDanaPose == DanaPose.B2) ? "Dildo0" : "Dildo", true);
				}
				if (gameState.vibeAttached)
				{
					State.attachments.Set((gameState.currentDanaPose != DanaPose.B2) ? "Vibe" : "Vibe0", true);
				}
				if (gameState.spermOnBack)
				{
					State.attachments.Set("Sperm_back", true);
				}
				if (gameState.spermOnAss)
				{
					State.attachments.Set("Sperm_ass", true);
				}
				if (gameState.spermInManko)
				{
					State.attachments.Set("Sperm_manko", true);
				}
				if (gameState.weltsLevel1)
				{
					State.attachments.Set("Welts1", true);
				}
				if (gameState.weltsLevel2)
				{
					State.attachments.Set("Welts2", true);
				}
				if (gameState.currentDanaPose == DanaPose.B2)
				{
					State.attachments.Set("Anal_big", true);
				}
			}
			if (State.spermOnDress != null && gameState.currentOutfit != OutfitState.Off)
			{
				if (gameState.spermOnBackOnDress)
				{
					State.spermOnDress.Set("Sperm_back", true);
				}
				if (gameState.spermOnAssOnDress)
				{
					State.spermOnDress.Set("Sperm_ass", true);
				}
			}
		}

		public DanaController()
		{
			autoBlinkSuppressOn = new HashSet<string>();
			poseNames = new List<string>();
			outfitFadeRoutines = new Dictionary<GameObject, Coroutine>();
		}
	}
}

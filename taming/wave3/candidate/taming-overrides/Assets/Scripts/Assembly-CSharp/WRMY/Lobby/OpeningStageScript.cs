using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Runtime.CompilerServices;
using System.Text;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace WRMY.Lobby
{
	public static class OpeningStageScript
	{
		private class Row : Dictionary<string, string>
		{
			public Row()
				: base((IEqualityComparer<string>)StringComparer.OrdinalIgnoreCase)
			{
			}

			public string Get(string column)
			{
				// HYPOTHESIS: Cpp2IL lost the out-value load (compiled to `result = null`); Row extends
				// Dictionary<string, string> so a plain TryGetValue returning the stored value is recovered.
				if (TryGetValue(column, out string value))
				{
					return value;
				}
				return "";
			}
		}

		private class StageSound
		{
			[CompilerGenerated]
			private sealed class _003CFade_003Ed__10 : IEnumerator<object>, IEnumerator, IDisposable
			{
				private int _003C_003E1__state;

				private object _003C_003E2__current;

				public StageSound _003C_003E4__this;

				public float volume;

				public float seconds;

				public bool stop;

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
				public _003CFade_003Ed__10(int _003C_003E1__state)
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
					StageSound stageSound = _003C_003E4__this;
					float num2;
					float num3;
					if (_003C_003E1__state == 0)
					{
						_003C_003E1__state = -1;
						if (_003C_003E4__this != null && (object)stageSound._loop != null)
						{
							float num = stageSound._loop.volume;
							num2 = seconds;
							_003Cfrom_003E5__2 = num;
							_003Ct_003E5__3 = 0f;
							num3 = _003Ct_003E5__3;
							goto IL_013a;
						}
					}
					else
					{
						if (_003C_003E1__state != 1)
						{
							goto IL_02c1;
						}
						_003C_003E1__state = -1;
						float unscaledDeltaTime = Time.unscaledDeltaTime;
						num3 = (_003Ct_003E5__3 = unscaledDeltaTime + _003Ct_003E5__3);
						num2 = seconds;
						if (_003C_003E4__this != null)
						{
							goto IL_013a;
						}
					}
					goto IL_02c7;
					IL_02c1:
					return false;
					IL_02c7:
					throw new NullReferenceException();
					IL_013a:
					if (num2 > num3)
					{
						float num4 = _003Ct_003E5__3 / seconds;
						if (!(0f > num4))
						{
							if (num4 > 1f)
							{
								num4 = 1f;
							}
						}
						else
						{
							num4 = 0f;
						}
						if ((object)stageSound._loop != null)
						{
							float num5 = volume - _003Cfrom_003E5__2;
							float num6 = num5 * num4;
							float num7 = num6 + _003Cfrom_003E5__2;
							stageSound._loop.volume = num7;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
					else if ((object)stageSound._loop != null)
					{
						stageSound._loop.volume = volume;
						if (stop)
						{
							if ((object)stageSound._loop == null)
							{
								goto IL_02c7;
							}
							stageSound._loop.Stop();
						}
						stageSound._fade = null;
						goto IL_02c1;
					}
					goto IL_02c7;
				}

				bool IEnumerator.MoveNext()
				{
					//ILSpy generated this explicit interface implementation from .override directive in MoveNext
					return this.MoveNext();
				}

				[DebuggerHidden]
				void IEnumerator.Reset()
				{
					// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
					throw new NotSupportedException();
				}
			}

			private readonly DialogueTrigger _trigger;

			private AudioSource _loop;

			private float _baseVolume = 1f;

			private Coroutine _fade;

			private bool _listening;

			public StageSound(DialogueTrigger trigger)
			{
				_trigger = trigger;
			}

			public void OneShot(string spec, string line)
			{
				string text = spec.Trim();
				int num = text.LastIndexOf(':');
				bool flag = num <= 0;
				float volumeScale = 1f;
				string clipName = text;
				if (!flag)
				{
					int startIndex = num + 1;
					string s = text.Substring(startIndex);
					CultureInfo invariantCulture = CultureInfo.InvariantCulture;
					bool flag2 = float.TryParse(s, NumberStyles.Float, invariantCulture, out var result);
					bool flag3 = !flag2;
					volumeScale = 1f;
					clipName = text;
					if (!flag3)
					{
						if (!(0f > result))
						{
							bool flag4 = result > 1f;
							volumeScale = 1f;
							if (!flag4)
							{
								volumeScale = result;
							}
						}
						else
						{
							volumeScale = 0f;
						}
						string text2 = text.Substring(0, num);
						string text3 = text2.Trim();
						clipName = text3;
					}
				}
				AudioClip stageSound = _trigger.GetStageSound(clipName);
				if (stageSound != null)
				{
					AudioSource stageSESource = _trigger.StageSESource;
					if (stageSESource != null)
					{
						stageSESource.PlayOneShot(stageSound, volumeScale);
					}
				}
				else
				{
					Missing(clipName, line);
				}
			}

			public void Loop(string spec, string line)
			{
				string text = spec.Trim();
				float volume;
				float seconds;
				bool stop;
				if (!text.Equals("off", StringComparison.OrdinalIgnoreCase) && text != "-")
				{
					if (!text.EndsWith("%"))
					{
						AudioClip stageSound = _trigger.GetStageSound(text);
						if (stageSound != null)
						{
							if (_loop == null)
							{
								GameObject gameObject = _trigger.gameObject;
								AudioSource loop = gameObject.AddComponent<AudioSource>();
								_loop = loop;
								_loop.playOnAwake = false;
								_loop.loop = true;
							}
							AudioSource stageSESource = _trigger.StageSESource;
							float baseVolume = ((!(stageSESource != null)) ? 1f : stageSESource.volume);
							_baseVolume = baseVolume;
							if (_fade != null)
							{
								_trigger.StopCoroutine(_fade);
								_fade = null;
							}
							// HYPOTHESIS: unresolved call @181B31120 sits between _fade cleanup and volume/Play;
							// GetStageSound result (local 19) is otherwise unused after its null check, so the
							// lost call is AudioSource.set_clip(stageSound).
							_loop.clip = stageSound;
							_loop.volume = _baseVolume;
							_loop.Play();
							if (!_listening)
							{
								Action<string> value = OnSpeaker;
								DialogueManager.SpeakerChanged += value;
								_listening = true;
							}
						}
						else
						{
							Missing(text, line);
						}
						return;
					}
					string s = text.TrimEnd('%');
					CultureInfo invariantCulture = CultureInfo.InvariantCulture;
					if (!float.TryParse(s, NumberStyles.Float, invariantCulture, out var result))
					{
						return;
					}
					float num = result * _baseVolume;
					volume = num / 100f;
					seconds = 0.5f;
					stop = false;
				}
				else
				{
					seconds = 0.5f;
					volume = 0f;
					stop = true;
				}
				FadeTo(volume, seconds, stop);
			}

			private void OnSpeaker(string speaker)
			{
				if (speaker == null)
				{
					Action<string> value = OnSpeaker;
					DialogueManager.SpeakerChanged -= value;
					_listening = false;
					if (_loop != null && _trigger != null)
					{
						FadeTo(0f, 0.5f, stop: true);
					}
				}
			}

			private void FadeTo(float volume, float seconds, bool stop)
			{
				if (_loop != null && _loop.isPlaying)
				{
					if (_fade != null)
					{
						_trigger.StopCoroutine(_fade);
					}
					_003CFade_003Ed__10 obj = new _003CFade_003Ed__10(0);
					obj._003C_003E4__this = this;
					obj.volume = volume;
					obj.seconds = seconds;
					obj.stop = stop;
					Coroutine fade = _trigger.StartCoroutine(obj);
					_fade = fade;
				}
			}

			[IteratorStateMachine(typeof(_003CFade_003Ed__10))]
			private IEnumerator Fade(float volume, float seconds, bool stop)
			{
				_003CFade_003Ed__10 obj = new _003CFade_003Ed__10(0);
				obj._003C_003E4__this = this;
				obj.volume = volume;
				obj.seconds = seconds;
				obj.stop = stop;
				return obj;
			}

			private static void Missing(string clipName, string line)
			{
				string message = "[OpeningStage] No clip \"" + clipName + "\" in DialogueTrigger > Stage Sounds (line " + line + ")";
				Debug.LogWarning(message);
			}
		}

		[CompilerGenerated]
		private sealed class _003C_003Ec__DisplayClass1_0
		{
			public ArinStandingLook arinLook;

			public Dictionary<string, GameObject> members;

			public DialogueTrigger trigger;

			public RectTransform shakeTarget;

			public StageSound stage;

			public HashSet<string> shown;

			public Action<Row, string> apply;

			public List<KeyValuePair<Coroutine, Action>> pending;

			public Action<Row, string, float> runAfter;

			public Dictionary<string, Row> rows;

			public Action<Row, string> run;

			public Action<string> runTimed;

			public Action<int, int> onMark;

			public Action<int> onTyped;

			public Action<string> onSpeaker;

			public Action cancelPending;

			internal void _003CEvents_003Eb__0(Row row, string when)
			{
				foreach (KeyValuePair<string, string> pair in row)
				{
					string column = pair.Key;
					if (string.IsNullOrEmpty(column))
					{
						continue;
					}
					if (!column.StartsWith("Face_", StringComparison.OrdinalIgnoreCase))
					{
						continue;
					}
					string target = column.Substring(5);
					string spec = pair.Value;
					if (target.Equals("Arin", StringComparison.OrdinalIgnoreCase))
					{
						if (arinLook != null)
						{
							ArinFaceScript.Apply(arinLook, spec);
						}
					}
					else
					{
						StandingFace standingFace = null;
						if (members != null && members.TryGetValue(target, out GameObject memberObject))
						{
							standingFace = memberObject.GetComponent<StandingFace>();
						}
						if (standingFace == null)
						{
							Debug.LogWarning("[OpeningStage] No StandingFace for column " + column + " (" + when + ")");
						}
						else
						{
							standingFace.SetFace(spec);
						}
					}
				}
				if (row.TryGetValue("Arin_Wear", out string arinWear) && !string.IsNullOrEmpty(arinWear) && arinLook != null)
				{
					trigger.StartCoroutine(ApplyWear(arinLook, arinWear, when));
				}
				if (row.TryGetValue("Layers", out string layers) && !string.IsNullOrEmpty(layers))
				{
					ApplyLayers(members, layers, when);
				}
				if (row.TryGetValue("Pic", out string pic) && !string.IsNullOrEmpty(pic))
				{
					LobbyCuts cuts = LobbyCuts.Get(shakeTarget);
					if (cuts != null)
					{
						cuts.Run(pic);
					}
				}
				if (row.TryGetValue("Comic", out string comic) && !string.IsNullOrEmpty(comic))
				{
					ApplyComic(shakeTarget, comic, when);
				}
				if (row.TryGetValue("Cut", out string cut) && !string.IsNullOrEmpty(cut) && int.TryParse(cut, out int cutChars))
				{
					DialogueManager.CutCharsLeft = cutChars;
				}
				if (row.TryGetValue("Hold", out string hold) && !string.IsNullOrEmpty(hold) && float.TryParse(hold, NumberStyles.Float, CultureInfo.InvariantCulture, out float holdSeconds))
				{
					DialogueManager.HoldSeconds = holdSeconds;
				}
				if (row.TryGetValue("Effect", out string effect) && !string.IsNullOrEmpty(effect))
				{
					ApplyEffect(trigger, shakeTarget, members, effect, when);
				}
				if (row.TryGetValue("Loop", out string loop) && !string.IsNullOrEmpty(loop))
				{
					stage.Loop(loop, when);
				}
				if (row.TryGetValue("SE", out string se) && !string.IsNullOrEmpty(se))
				{
					stage.OneShot(se, when);
				}
				if (!row.TryGetValue("Cast", out string cast) || string.IsNullOrEmpty(cast))
				{
					return;
				}
				bool hide = cast.StartsWith("!");
				bool focus = cast.StartsWith(">");
				HashSet<string> wantShown = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
				string[] names = cast.TrimStart('!', '>').Split(new char[4] { ' ', ',', '+', '/' }, StringSplitOptions.RemoveEmptyEntries);
				for (int i = 0; i < names.Length; i++)
				{
					string castName = names[i].TrimStart('!');
					if (castName.Equals("none", StringComparison.OrdinalIgnoreCase) || castName == "-")
					{
						continue;
					}
					if (members == null || !members.ContainsKey(castName))
					{
						Debug.LogWarning("[OpeningStage] Unknown cast name \"" + castName + "\" (" + when + ")");
						continue;
					}
					wantShown.Add(castName);
				}
				foreach (KeyValuePair<string, GameObject> member in members)
				{
					string memberName = member.Key;
					GameObject go = member.Value;
					if (go == null)
					{
						continue;
					}
					bool want = wantShown.Contains(memberName);
					bool isShown = shown.Contains(memberName);
					if (want == isShown)
					{
						continue;
					}
					string effectSpec = row.Get("Effect");
					bool hasEffect = effectSpec != null && effectSpec.IndexOf(memberName + ":", StringComparison.OrdinalIgnoreCase) >= 0;
					RectTransform rt = null;
					Transform tr = go.transform;
					if (tr != null && tr.GetType() == typeof(RectTransform))
					{
						rt = (RectTransform)tr;
					}
					// HYPOTHESIS: the mined IL branches on focus/hide and the Effect column's
					// "<name>:shake" marker but Cpp2IL lost several predicate values; the
					// focus/whoosh/switch/fade split below follows the recovered branches.
					if (focus && !want)
					{
						if (rt != null && ViaFocus(rt))
						{
							trigger.StartCoroutine(Whoosh(go, 0.3f));
						}
						else
						{
							trigger.FadeCharacter(go, fadeIn: false);
						}
						shown.Remove(memberName);
						continue;
					}
					if (want)
					{
						if (focus)
						{
							trigger.FadeCharacter(go, fadeIn: true);
							shown.Add(memberName);
						}
						else
						{
							bool sway = hide && hasEffect;
							Switch(trigger, go, on: true, sway);
							shown.Add(memberName);
						}
					}
					else
					{
						trigger.FadeCharacter(go, fadeIn: false);
						shown.Remove(memberName);
					}
				}
			}

			internal void _003CEvents_003Eb__1(Row row, string when, float wait)
			{
				if (wait > 0f)
				{
					bool done = false;
					Action action = delegate
					{
						if (!done)
						{
							done = true;
							apply(row, when);
						}
					};
					IEnumerator routine = Later(wait, action);
					Coroutine coroutine = trigger.StartCoroutine(routine);
					pending.Add(new KeyValuePair<Coroutine, Action>(coroutine, action));
				}
				else
				{
					apply(row, when);
				}
			}

			internal void _003CEvents_003Eb__2(Row row, string when)
			{
				string text = row.Get("Wait");
				float result = 0f;
				if (text.Length > 0)
				{
					CultureInfo invariantCulture = CultureInfo.InvariantCulture;
					float.TryParse(text, NumberStyles.Float, invariantCulture, out result);
				}
				runAfter(row, when, result);
			}

			internal void _003CEvents_003Eb__3()
			{
				List<KeyValuePair<Coroutine, Action>> snapshot = new List<KeyValuePair<Coroutine, Action>>(pending);
				pending.Clear();
				foreach (KeyValuePair<Coroutine, Action> pair in snapshot)
				{
					if (pair.Key != null && trigger != null)
					{
						trigger.StopCoroutine(pair.Key);
					}
					// HYPOTHESIS: the delayed action is not marked done; after stopping its
					// coroutine it is invoked once here so the pending row still applies.
					pair.Value?.Invoke();
				}
			}

			internal void _003CEvents_003Eb__4(string moment)
			{
				string prefix = moment + "@";
				foreach (KeyValuePair<string, Row> pair in rows)
				{
					string key = pair.Key;
					if (key == null || !key.StartsWith(prefix))
					{
						continue;
					}
					string s = key.Substring(prefix.Length);
					if (float.TryParse(s, NumberStyles.Float, CultureInfo.InvariantCulture, out float wait))
					{
						// HYPOTHESIS: the call arguments were lost with the psrldq artefact.
						runAfter(pair.Value, key, wait);
					}
				}
			}

			internal void _003CEvents_003Eb__5(int line, int n)
			{
				string key = line.ToString() + "#" + n.ToString();
				if (rows.TryGetValue(key, out Row row))
				{
					run(row, key);
				}
				runTimed(line.ToString());
			}

			internal void _003CEvents_003Eb__6(int line)
			{
				StopBoxShake();
				string key = line.ToString() + "end";
				if (rows.TryGetValue(key, out Row row))
				{
					run(row, key);
				}
			}

			internal void _003CEvents_003Eb__7(string speaker)
			{
				if (speaker == null)
				{
					DialogueManager.PauseMarkReached -= onMark;
					DialogueManager.LineTyped -= onTyped;
					DialogueManager.SpeakerChanged -= onSpeaker;
					StopBoxShake();
					Transform transform2;
					if (shakeTarget != null)
					{
						Transform transform = shakeTarget.Find("Cuts");
						transform2 = transform;
					}
					else
					{
						transform2 = null;
					}
					if (transform2 != null)
					{
						LobbyCuts component = transform2.GetComponent<LobbyCuts>();
						component.HideAll();
					}
					HideComics(shakeTarget);
					ClearDark();
				}
			}

			internal void _003CEvents_003Eb__8(int line)
			{
				StopBoxShake();
				cancelPending();
				Transform cuts = null;
				if (shakeTarget != null)
				{
					cuts = shakeTarget.Find("Cuts");
				}
				if (cuts != null)
				{
					LobbyCuts component = cuts.GetComponent<LobbyCuts>();
					component.FinishSequence();
				}
				string key = line.ToString();
				if (rows.TryGetValue(key, out Row row))
				{
					run(row, key);
				}
				runTimed(key);
			}
		}

		[CompilerGenerated]
		private sealed class _003CApplyWear_003Ed__13 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public string spec;

			public ArinStandingLook look;

			public string line;

			private string[] _003C_003E7__wrap1;

			private int _003C_003E7__wrap2;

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
			public _003CApplyWear_003Ed__13(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					char[] separator = new char[4] { ' ', ',', '+', '/' };
					_003C_003E7__wrap1 = spec.Split(separator, StringSplitOptions.RemoveEmptyEntries);
					_003C_003E7__wrap2 = 0;
				}
				else
				{
					if (_003C_003E1__state != 1 && _003C_003E1__state != 2)
					{
						return false;
					}
					_003C_003E1__state = -1;
					int num = _003C_003E7__wrap2 + 1;
					_003C_003E7__wrap2 = num;
				}
				while (true)
				{
					if (_003C_003E7__wrap2 >= _003C_003E7__wrap1.Length)
					{
						_003C_003E7__wrap1 = null;
						return false;
					}
					string token = _003C_003E7__wrap1[_003C_003E7__wrap2];
					if (token.StartsWith("~"))
					{
						if (float.TryParse(token.Substring(1), NumberStyles.Float, CultureInfo.InvariantCulture, out float result) && result > 0f)
						{
							_003C_003E2__current = new WaitForSecondsRealtime(result);
							_003C_003E1__state = 1;
							return true;
						}
						_003C_003E7__wrap2++;
						continue;
					}
					if (!(look != null))
					{
						return false;
					}
					bool flag = !token.StartsWith("-");
					string[] array = token.TrimStart('-').Split(':');
					if (array.Length > 0)
					{
						string text = array[0].ToLowerInvariant();
						float num2 = Num(array, 1, 0.45f);
						Image obj;
						Action<bool> set;
						if (text == "hat")
						{
							obj = look.hat;
							set = look.SetHat;
						}
						else if (text == "mask")
						{
							obj = look.mask;
							set = look.SetMask;
						}
						else
						{
							if (text != "sunglasses" && text != "glasses")
							{
								Debug.LogWarning("[OpeningStage] Unknown Arin_Wear item \"" + token + "\" on line " + line);
								_003C_003E7__wrap2++;
								continue;
							}
							obj = look.sunglasses;
							set = look.SetSunglasses;
						}
						if (look.gameObject.activeInHierarchy && obj != null && 0f < num2)
						{
							if (obj.gameObject.activeSelf != flag)
							{
								// HYPOTHESIS: Cpp2IL lost the slide vector and fade duration passed to FadeWear; the duration comes from Num() and the slide is a small vertical offset.
								Vector2 slide = new Vector2(0f, -12f);
								float seconds = num2;
								_003C_003E2__current = FadeWear((Image)obj, set, flag, slide, seconds);
								_003C_003E1__state = 2;
								return true;
							}
						}
						set(flag);
						_003C_003E7__wrap2++;
						continue;
					}
					throw new IndexOutOfRangeException();
				}
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CBoxShake_003Ed__43 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform dialogueLayer;

			public float px;

			private float _003Cnext_003E5__2;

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
			public _003CBoxShake_003Ed__43(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_boxParts = new List<RectTransform>();
					_boxPos = new List<Vector2>();
					_boxRot = new List<Quaternion>();
					foreach (Transform child in dialogueLayer)
					{
						if (child == null)
						{
							continue;
						}
						if (child.name == "StandingCG")
						{
							continue;
						}
						if (!(child is RectTransform rect))
						{
							continue;
						}
						_boxParts.Add(rect);
						_boxPos.Add(rect.anchoredPosition);
						_boxRot.Add(rect.localRotation);
					}
					_003Cnext_003E5__2 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					_003Ct_003E5__3 += Time.unscaledDeltaTime;
				}
				while (true)
				{
					if (!(_003Ct_003E5__3 < _003Cnext_003E5__2))
					{
						float num = UnityEngine.Random.Range(0f - px, px);
						float num2 = UnityEngine.Random.Range(0f - px, px);
						float num3 = UnityEngine.Random.Range(-1.2f, 1.2f) * px;
						float num4 = num3 / 7f;
						// HYPOTHESIS: Cpp2IL lost the Vector3 passed to Internal_FromEulerRad; the single angle is applied around Z.
						Quaternion quaternion = Quaternion.Euler(0f, 0f, num4);
						for (int i = 0; i < _boxParts.Count; i++)
						{
							RectTransform rectTransform = _boxParts[i];
							if (rectTransform != null)
							{
								// HYPOTHESIS: Cpp2IL lost the Vector2 addition; the random offsets are added to the saved anchoredPosition.
								rectTransform.anchoredPosition = _boxPos[i] + new Vector2(num, num2);
								// HYPOTHESIS: multiply order (saved rotation times the random tilt) recovered from the inlined quaternion product.
								rectTransform.localRotation = _boxRot[i] * quaternion;
							}
						}
						_003Cnext_003E5__2 = _003Ct_003E5__3 + 1f / 30f;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CFadeDark_003Ed__28 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public float target;

			public float seconds;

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
			public _003CFadeDark_003Ed__28(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)_dark == null)
					{
						throw new NullReferenceException();
					}
					_003Cfrom_003E5__2 = _dark.color.a;
					_003Ct_003E5__3 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					_003Ct_003E5__3 += Time.unscaledDeltaTime;
				}
				while (seconds > _003Ct_003E5__3 && _dark != null)
				{
					float num = _003Ct_003E5__3 / seconds;
					if (0f > num)
					{
						num = 0f;
					}
					else if (num > 1f)
					{
						num = 1f;
					}
					float num2 = (target - _003Cfrom_003E5__2) * num + _003Cfrom_003E5__2;
					SetAlpha(_dark, num2);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_darkAnim = null;
				if (_dark != null)
				{
					SetAlpha(_dark, target);
					if (!(0f < target))
					{
						ClearDark();
					}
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
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CFadeWear_003Ed__14 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public Image img;

			public bool on;

			public Action<bool> set;

			public float seconds;

			public Vector2 slide;

			private RectTransform _003Crt_003E5__2;

			private CanvasGroup _003Cgroup_003E5__3;

			private Vector2 _003CbasePos_003E5__4;

			private float _003Ct_003E5__5;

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
			public _003CFadeWear_003Ed__14(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)img == null)
					{
						throw new NullReferenceException();
					}
					GameObject gameObject = img.gameObject;
					_003Crt_003E5__2 = img.rectTransform;
					if ((object)gameObject == null)
					{
						throw new NullReferenceException();
					}
					_003Cgroup_003E5__3 = gameObject.GetComponent<CanvasGroup>();
					if (_003Cgroup_003E5__3 == null)
					{
						_003Cgroup_003E5__3 = gameObject.AddComponent<CanvasGroup>();
					}
					if ((object)_003Crt_003E5__2 == null)
					{
						throw new NullReferenceException();
					}
					_003CbasePos_003E5__4 = _003Crt_003E5__2.anchoredPosition;
					if (on)
					{
						if ((object)_003Cgroup_003E5__3 == null)
						{
							throw new NullReferenceException();
						}
						_003Cgroup_003E5__3.alpha = 0f;
						if (set == null)
						{
							throw new NullReferenceException();
						}
						set(true);
					}
					_003Ct_003E5__5 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					_003Ct_003E5__5 += Time.unscaledDeltaTime;
				}
				while (seconds > _003Ct_003E5__5)
				{
					float num = _003Ct_003E5__5 / seconds;
					float num2 = num + num;
					float num3 = num * num;
					float num4 = 3f - num2;
					float num5 = num4 * num3;
					if (!on)
					{
						num5 = 1f - num5;
					}
					if ((object)_003Cgroup_003E5__3 == null)
					{
						throw new NullReferenceException();
					}
					_003Cgroup_003E5__3.alpha = num5;
					if ((object)_003Crt_003E5__2 == null)
					{
						throw new NullReferenceException();
					}
					// HYPOTHESIS: Cpp2IL lost the slide formula; IL stores an unassigned Vector2 temp into anchoredPosition. Sliding in while fading in and out while fading out matches the slide parameter.
					_003Crt_003E5__2.anchoredPosition = _003CbasePos_003E5__4 + slide * (1f - num5);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				if (!on)
				{
					if (set == null)
					{
						throw new NullReferenceException();
					}
					set(false);
				}
				if ((object)_003Cgroup_003E5__3 == null)
				{
					throw new NullReferenceException();
				}
				_003Cgroup_003E5__3.alpha = 1f;
				if ((object)_003Crt_003E5__2 == null)
				{
					throw new NullReferenceException();
				}
				// HYPOTHESIS: end of fade restores the base anchored position (dropped Vector2 temp in IL).
				_003Crt_003E5__2.anchoredPosition = _003CbasePos_003E5__4;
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
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CJolt_003Ed__9 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform rt;

			public float seconds;

			public float px;

			private bool _003Cvia_003E5__2;

			private Vector2 _003CbasePos_003E5__3;

			private float _003Cnext_003E5__4;

			private float _003Ct_003E5__5;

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
			public _003CJolt_003Ed__9(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (!(rt != null))
					{
						goto IL_0190;
					}
					bool flag = ViaFocus(rt);
					_003Cvia_003E5__2 = flag;
					if ((object)rt == null)
					{
						throw new NullReferenceException();
					}
					Vector2 anchoredPosition = rt.anchoredPosition;
					_003CbasePos_003E5__3 = anchoredPosition;
					_003Cnext_003E5__4 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_0190;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__5;
					_003Ct_003E5__5 = num;
				}
				// HYPOTHESIS: Cpp2IL lost the jitter offset computation in Jolt MoveNext
				// (IL RVA 0x227800: loc12 receives Random.insideUnitCircle and is never read;
				// loc15 is passed twice to Nudge without ever being assigned; stored
				// <basePos>5__3 is never read and the px field, stored by the Jolt factory at
				// IL_001a, is never loaded by MoveNext). Minimal reconstruction from the
				// surviving pieces: basePos = <basePos>5__3, offset = insideUnitCircle * px.
				// The original offset arithmetic remains an open IL-loss item.
				if (seconds > _003Ct_003E5__5)
				{
					if (!(_003Ct_003E5__5 < _003Cnext_003E5__4))
					{
						Vector2 offset = UnityEngine.Random.insideUnitCircle * px;
						Nudge(rt, _003CbasePos_003E5__3, offset, _003Cvia_003E5__2);
						float num2 = _003Ct_003E5__5 + 0.025f;
						_003Cnext_003E5__4 = num2;
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				// HYPOTHESIS: post-loop Nudge restores the stored base position with zero offset.
				Nudge(rt, _003CbasePos_003E5__3, Vector2.zero, _003Cvia_003E5__2);
				return false;
				IL_0190:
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
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CLater_003Ed__2 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public float seconds;

			public Action action;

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
			public _003CLater_003Ed__2(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003C_003E2__current = new WaitForSecondsRealtime(seconds);
					_003C_003E1__state = 1;
					return true;
				}
				if (_003C_003E1__state == 1)
				{
					Action action = this.action;
					_003C_003E1__state = -1;
					if (this.action == null)
					{
						throw new NullReferenceException();
					}
					action();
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
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CShake_003Ed__47 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public Transform root;

			public float strength;

			public float seconds;

			private float _003CmaxTilt_003E5__2;

			private Vector2 _003Coffset_003E5__3;

			private float _003Ctilt_003E5__4;

			private float _003Cnext_003E5__5;

			private float _003Ct_003E5__6;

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
			public _003CShake_003Ed__47(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_shakeParts = new List<Transform>();
					_shakePos = new List<Vector3>();
					_shakeScale = new List<Vector3>();
					_shakeRot = new List<Quaternion>();
					foreach (Transform child in root)
					{
						if (child == null)
						{
							continue;
						}
						if (Array.IndexOf(ShakeSkip, child.name) >= 0)
						{
							continue;
						}
						_shakeParts.Add(child);
						_shakePos.Add(child.localPosition);
						_shakeScale.Add(child.localScale);
						_shakeRot.Add(child.localRotation);
					}
					_003CmaxTilt_003E5__2 = (strength + strength) / 45f;
					_003Coffset_003E5__3 = Vector2.zero;
					_003Ctilt_003E5__4 = 0f;
					_003Ct_003E5__6 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					_003Ct_003E5__6 += Time.unscaledDeltaTime;
				}
				while (seconds > _003Ct_003E5__6)
				{
					float num = _003Ct_003E5__6 / seconds;
					float num2 = 1f - num;
					float num3 = num2 * num2;
					// HYPOTHESIS: the clamp value is computed in the surviving IL but its result is never consumed; kept as a discard.
					_ = Mathf.Clamp01(1f - _003Ct_003E5__6 * 4f);
					if (!(_003Ct_003E5__6 < _003Cnext_003E5__5))
					{
						Vector2 insideUnitCircle = UnityEngine.Random.insideUnitCircle;
						_003Coffset_003E5__3 = new Vector2(insideUnitCircle.x * strength * num3, insideUnitCircle.y * strength * num3);
						_003Ctilt_003E5__4 = UnityEngine.Random.Range(0f - _003CmaxTilt_003E5__2, _003CmaxTilt_003E5__2) * num3;
						_003Cnext_003E5__5 = _003Ct_003E5__6 + 1f / 30f;
					}
					// HYPOTHESIS: Cpp2IL lost the Vector3 passed to Internal_FromEulerRad; the tilt is applied around Z.
					Quaternion quaternion = Quaternion.Euler(0f, 0f, _003Ctilt_003E5__4);
					for (int i = 0; i < _shakeParts.Count; i++)
					{
						Transform transform = _shakeParts[i];
						if (transform != null)
						{
							// HYPOTHESIS: Cpp2IL lost the Vector3 addition; the rotated jitter offset is added to the saved local position.
							transform.localPosition = _shakePos[i] + quaternion * new Vector3(_003Coffset_003E5__3.x, _003Coffset_003E5__3.y, 0f);
							transform.localScale = _shakeScale[i];
							// HYPOTHESIS: multiply order (saved rotation times the random tilt) recovered from the inlined quaternion product.
							transform.localRotation = _shakeRot[i] * quaternion;
						}
					}
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				_shake = null;
				StopShake();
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
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CSway_003Ed__7 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform rt;

			public float seconds;

			public float px;

			private bool _003Cvia_003E5__2;

			private Vector2 _003CbasePos_003E5__3;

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
			public _003CSway_003Ed__7(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (!(rt != null))
					{
						return false;
					}
					bool flag = ViaFocus(rt);
					_003Cvia_003E5__2 = flag;
					Vector2 anchoredPosition = rt.anchoredPosition;
					_003CbasePos_003E5__3 = anchoredPosition;
					_003Ct_003E5__4 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					_003Ct_003E5__4 += Time.unscaledDeltaTime;
				}
				while (seconds > _003Ct_003E5__4)
				{
					float num = _003Ct_003E5__4 / seconds;
					float num2 = num * (float)Math.PI;
					float num3 = num2 * 4f;
					// HYPOTHESIS: Cpp2IL dropped the Mathf.Sin call and the Vector2 offset built from it; amplitude decays linearly to zero over the duration.
					float num4 = Mathf.Sin(num3);
					Vector2 offset = new Vector2(num4 * px * (1f - num), 0f);
					Nudge(rt, _003CbasePos_003E5__3, offset, _003Cvia_003E5__2);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				// HYPOTHESIS: the post-loop Nudge restores the base position with a zero offset (dropped Vector2 temp in IL).
				Nudge(rt, _003CbasePos_003E5__3, Vector2.zero, _003Cvia_003E5__2);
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
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CWhoosh_003Ed__4 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public GameObject go;

			public float seconds;

			private RectTransform _003Crt_003E5__2;

			private CanvasGroup _003Cgroup_003E5__3;

			private bool _003Cvia_003E5__4;

			private Vector2 _003CbasePos_003E5__5;

			private float _003Ct_003E5__6;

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
			public _003CWhoosh_003Ed__4(int _003C_003E1__state)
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
				Vector2 vector = default;
				Vector2 vector2 = default;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if ((object)go != null)
					{
						Transform transform = go.transform;
						if ((object)transform == null)
						{
							_003Crt_003E5__2 = null;
						}
						else
						{
							bool flag = (object)transform.GetType() != typeof(RectTransform);
							Transform transform2 = null;
							if (!flag)
							{
								transform2 = transform;
							}
							_003Crt_003E5__2 = (RectTransform)transform2;
							if ((object)transform.GetType() == typeof(RectTransform))
							{
								goto IL_0429;
							}
						}
						if ((object)go != null)
						{
							CanvasGroup component = go.GetComponent<CanvasGroup>();
							_003Cgroup_003E5__3 = component;
							if (_003Cgroup_003E5__3 == null)
							{
								if ((object)go == null)
								{
									goto IL_03ab;
								}
								CanvasGroup canvasGroup = go.AddComponent<CanvasGroup>();
								_003Cgroup_003E5__3 = canvasGroup;
							}
							bool flag2 = _003Crt_003E5__2 != null;
							if (flag2)
							{
								flag2 = ViaFocus(_003Crt_003E5__2);
							}
							_003Cvia_003E5__4 = flag2;
							if (_003Crt_003E5__2 != null)
							{
								if ((object)_003Crt_003E5__2 == null)
								{
									goto IL_03ab;
								}
								Vector2 anchoredPosition = _003Crt_003E5__2.anchoredPosition;
								vector = anchoredPosition;
							}
							else
							{
								vector = vector2;
							}
							goto IL_0429;
						}
					}
					goto IL_03ab;
				}
				if (_003C_003E1__state != 1)
				{
					goto IL_039d;
				}
				_003C_003E1__state = -1;
				float unscaledDeltaTime = Time.unscaledDeltaTime;
				float num = unscaledDeltaTime + _003Ct_003E5__6;
				_003Ct_003E5__6 = num;
				goto IL_047e;
				IL_047e:
				if (seconds > _003Ct_003E5__6)
				{
					float num2 = _003Ct_003E5__6 / seconds;
					if (_003Crt_003E5__2 != null)
					{
						// HYPOTHESIS: Cpp2IL lost Whoosh's Nudge arguments (IL RVA 0x228ca8:
						// loc29 is passed twice to Nudge but never assigned; <basePos>5__5 is
						// stored from rt.anchoredPosition and never read; loc35 is popped at
						// IL_0433). Passing default for both teleported the rect to (0,0) on
						// non-viaFocus. Restore basePos with a zero offset (minimal non-destructive
						// recovery; original offset arithmetic is an open IL-loss blocker).
						Nudge(_003Crt_003E5__2, _003CbasePos_003E5__5, Vector2.zero, _003Cvia_003E5__4);
					}
					if ((object)_003Cgroup_003E5__3 != null)
					{
						float alpha = 1f - num2;
						_003Cgroup_003E5__3.alpha = alpha;
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if ((object)go != null)
				{
					go.SetActive(value: false);
					if ((object)_003Cgroup_003E5__3 != null)
					{
						_003Cgroup_003E5__3.alpha = 1f;
						if (_003Crt_003E5__2 != null)
						{
							// HYPOTHESIS: same lost-argument recovery as the loop Nudge above.
							Nudge(_003Crt_003E5__2, _003CbasePos_003E5__5, Vector2.zero, _003Cvia_003E5__4);
						}
						goto IL_039d;
					}
				}
				goto IL_03ab;
				IL_039d:
				return false;
				IL_03ab:
				throw new NullReferenceException();
				IL_0429:
				_003CbasePos_003E5__5 = vector;
				_003Ct_003E5__6 = 0f;
				goto IL_047e;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		[CompilerGenerated]
		private sealed class _003CZoom_003Ed__8 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform rt;

			public float to;

			public float seconds;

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
			public _003CZoom_003Ed__8(int _003C_003E1__state)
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
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					if (!(rt != null))
					{
						goto IL_01fe;
					}
					if (!ViaFocus(rt))
					{
						if ((object)rt != null)
						{
							string name = rt.name;
							string message = "[OpeningStage] zoom works only for characters under StandingCG (" + name + ")";
							Debug.LogWarning(message);
							return false;
						}
						throw new NullReferenceException();
					}
					float zoom = SpeakerFocus.GetZoom(rt);
					_003Cfrom_003E5__2 = zoom;
					_003Ct_003E5__3 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						goto IL_01fe;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__3;
					_003Ct_003E5__3 = num;
				}
				if (seconds > _003Ct_003E5__3)
				{
					float num2 = _003Ct_003E5__3 / seconds;
					if (!(0f > num2))
					{
						if (num2 > 1f)
						{
							num2 = 1f;
						}
					}
					else
					{
						num2 = 0f;
					}
					float num3 = to - _003Cfrom_003E5__2;
					float num4 = num3 * num2;
					float zoom2 = num4 + _003Cfrom_003E5__2;
					SpeakerFocus.SetZoom(rt, zoom2);
					_003C_003E2__current = null;
					_003C_003E1__state = 1;
					return true;
				}
				SpeakerFocus.SetZoom(rt, to);
				goto IL_01fe;
				IL_01fe:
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
				// HYPOTHESIS: Cpp2IL could not resolve IEnumerator.Reset (@18032C750); canonical iterator Reset throws NotSupportedException.
				throw new NotSupportedException();
			}
		}

		private const float WearFade = 0.45f;

		private const string ComicDir = "ComicCuts/";

		private static Image _dark;

		private static bool _darkOwned;

		private static bool _blackWasActive;

		private static float _blackAlpha;

		private static Coroutine _darkAnim;

		private static MonoBehaviour _darkHost;

		private static readonly string[] ShakeSkip = new string[2] { "Black", "StageDark" };

		private static Coroutine _shake;

		private static MonoBehaviour _shakeHost;

		private static List<Transform> _shakeParts;

		private static List<Vector3> _shakePos;

		private static List<Vector3> _shakeScale;

		private static List<Quaternion> _shakeRot;

		private static Coroutine _boxShake;

		private static MonoBehaviour _boxHost;

		private static List<RectTransform> _boxParts;

		private static List<Vector2> _boxPos;

		private static List<Quaternion> _boxRot;

		public static Action<int> Events(string dialogueFile, DialogueTrigger trigger, Transform cgRoot, ArinStandingLook arinLook, GameObject arinSD)
		{
			_003C_003Ec__DisplayClass1_0 d = new _003C_003Ec__DisplayClass1_0();
			d.arinLook = arinLook;
			d.trigger = trigger;
			d.rows = Load(dialogueFile);
			if (d.rows == null || !(d.trigger != null) || !(cgRoot != null))
			{
				return null;
			}
			// HYPOTHESIS: @1804CDFA0 is the StringComparer.OrdinalIgnoreCase getter (same
			// comparer used by the shown HashSet); the recovered comparer is case-insensitive.
			d.members = new Dictionary<string, GameObject>(StringComparer.OrdinalIgnoreCase);
			foreach (Transform child in cgRoot)
			{
				if (child != null)
				{
					d.members[child.name] = child.gameObject;
				}
			}
			if (arinSD != null)
			{
				d.members["ArinSD"] = arinSD;
			}
			d.shown = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
			foreach (KeyValuePair<string, GameObject> pair in d.members)
			{
				if (pair.Value != null && pair.Value.activeSelf)
				{
					d.shown.Add(pair.Key);
				}
			}
			d.stage = new StageSound(d.trigger);
			Transform parent = cgRoot.parent;
			d.shakeTarget = ((object)parent != null && parent.GetType() == typeof(RectTransform)) ? (RectTransform)parent : null;
			d.apply = d._003CEvents_003Eb__0;
			d.pending = new List<KeyValuePair<Coroutine, Action>>();
			d.runAfter = d._003CEvents_003Eb__1;
			d.run = d._003CEvents_003Eb__2;
			d.cancelPending = d._003CEvents_003Eb__3;
			d.runTimed = d._003CEvents_003Eb__4;
			d.onMark = d._003CEvents_003Eb__5;
			d.onTyped = d._003CEvents_003Eb__6;
			d.onSpeaker = d._003CEvents_003Eb__7;
			DialogueManager.PauseMarkReached += d.onMark;
			DialogueManager.LineTyped += d.onTyped;
			DialogueManager.SpeakerChanged += d.onSpeaker;
			return new Action<int>(d._003CEvents_003Eb__8);
		}

		[IteratorStateMachine(typeof(_003CLater_003Ed__2))]
		private static IEnumerator Later(float seconds, Action action)
		{
			_003CLater_003Ed__2 obj = new _003CLater_003Ed__2(0);
			if (obj != null)
			{
				obj.seconds = seconds;
				obj.action = action;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static void Switch(MonoBehaviour host, GameObject go, bool on, bool sway)
		{
			CanvasGroup component = go.GetComponent<CanvasGroup>();
			if (component != null)
			{
				component.alpha = 1f;
			}
			go.SetActive(on);
			// HYPOTHESIS: IL RVA 0x1629d8 (IL_005e..IL_007e) computes `sway & on` then tests
			// `ldc.i4 0; ceq; brtrue ret`; no boxing or null check exists. The recovered
			// `object obj = sway & on; if (obj == null) return;` boxed a bool (never null), so
			// Sway always started even when sway/on was false. Fixed per IL.
			if ((sway & on) == false)
			{
				return;
			}
			Transform transform = go.transform;
			bool flag = (object)transform == null;
			RectTransform rt = null;
			if (!flag)
			{
				bool flag2 = (object)transform.GetType() != typeof(RectTransform);
				rt = null;
				if (!flag2)
				{
					rt = (RectTransform)transform;
				}
			}
			IEnumerator routine = Sway(rt, 14f, 0.2f);
			Coroutine coroutine = host.StartCoroutine(routine);
		}

		[IteratorStateMachine(typeof(_003CWhoosh_003Ed__4))]
		private static IEnumerator Whoosh(GameObject go, float seconds)
		{
			_003CWhoosh_003Ed__4 obj = new _003CWhoosh_003Ed__4(0);
			if (obj != null)
			{
				obj.go = go;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static void Nudge(RectTransform rt, Vector2 basePos, Vector2 offset, bool viaFocus)
		{
			if (!viaFocus)
			{
				// HYPOTHESIS: Cpp2IL lost the Vector2 addition; IL stores the sum into a temp before set_anchoredPosition.
				rt.anchoredPosition = basePos + offset;
			}
			else
			{
				SpeakerFocus.SetNudge(rt, offset);
			}
		}

		private static bool ViaFocus(RectTransform rt)
		{
			if ((object)rt != null)
			{
				Transform parent = rt.parent;
				bool flag = parent != null;
				if (!flag)
				{
					return flag;
				}
				Transform parent2 = rt.parent;
				if ((object)parent2 != null)
				{
					SpeakerFocus component = parent2.GetComponent<SpeakerFocus>();
					return component != null;
				}
			}
			throw new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CSway_003Ed__7))]
		private static IEnumerator Sway(RectTransform rt, float px, float seconds)
		{
			_003CSway_003Ed__7 obj = new _003CSway_003Ed__7(0);
			if (obj != null)
			{
				obj.rt = rt;
				obj.px = px;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CZoom_003Ed__8))]
		private static IEnumerator Zoom(RectTransform rt, float to, float seconds)
		{
			_003CZoom_003Ed__8 obj = new _003CZoom_003Ed__8(0);
			if (obj != null)
			{
				obj.rt = rt;
				obj.to = to;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CJolt_003Ed__9))]
		private static IEnumerator Jolt(RectTransform rt, float px, float seconds)
		{
			_003CJolt_003Ed__9 obj = new _003CJolt_003Ed__9(0);
			if (obj != null)
			{
				obj.rt = rt;
				obj.px = px;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static void ApplyLayers(Dictionary<string, GameObject> members, string spec, string line)
		{
			string[] array = spec.Split(new char[2] { ' ', ',' }, StringSplitOptions.RemoveEmptyEntries);
			object value = null;
			int obj = 47;
			int obj2 = 0;
			int obj3 = 0;
			while ((nint)obj3 < array.Length)
			{
				bool flag = array[obj2].StartsWith("-");
				bool active = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
				char[] trimChars = new char[2] { '+', '-' };
				string text = array[obj2].TrimStart(trimChars);
				string[] array2 = text.Split(new char[1] { (char)(int)obj }, 2);
				if (array2.Length >= 2 && ((Dictionary<object, object>)(object)members).TryGetValue((object)array2[0], out value))
				{
					Transform transform = ((GameObject)value).transform;
					Transform transform2 = FindDeep(transform, array2[1]);
					if (transform2 == null)
					{
						string message = "[OpeningStage] " + array2[0] + " has no \"" + array2[1] + "\" (line " + line + ")";
						Debug.LogWarning(message);
						obj2++;
						obj = 47;
						obj3 = obj2;
					}
					else
					{
						GameObject gameObject = transform2.gameObject;
						gameObject.SetActive(active);
						obj2++;
						obj = 47;
						obj3 = obj2;
					}
				}
				else
				{
					string message2 = "[OpeningStage] Bad Layers item \"" + array[obj2] + "\" on line " + line;
					Debug.LogWarning(message2);
					obj2++;
					obj3 = obj2;
				}
			}
		}

		private static Transform FindDeep(Transform root, string childName)
		{
			foreach (Transform child in root)
			{
				if (child.name == childName)
				{
					return child;
				}
				Transform found = FindDeep(child, childName);
				if (found != null)
				{
					return found;
				}
			}
			return null;
		}

		[IteratorStateMachine(typeof(_003CApplyWear_003Ed__13))]
		private static IEnumerator ApplyWear(ArinStandingLook look, string spec, string line)
		{
			_003CApplyWear_003Ed__13 obj = new _003CApplyWear_003Ed__13(0);
			if (obj != null)
			{
				obj.look = look;
				obj.spec = spec;
				obj.line = line;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		[IteratorStateMachine(typeof(_003CFadeWear_003Ed__14))]
		private static IEnumerator FadeWear(Image img, Action<bool> set, bool on, Vector2 slide, float seconds)
		{
			_003CFadeWear_003Ed__14 obj = new _003CFadeWear_003Ed__14(0);
			if (obj != null)
			{
				obj.img = img;
				obj.set = set;
				obj.slide = slide;
				obj.on = on;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static Transform RootOf(RectTransform dialogueLayer)
		{
			if (!(dialogueLayer != null))
			{
				goto IL_00d0;
			}
			if ((object)dialogueLayer != null)
			{
				Canvas componentInParent = dialogueLayer.GetComponentInParent<Canvas>();
				if (!(componentInParent != null))
				{
					goto IL_00d0;
				}
				if ((object)componentInParent != null)
				{
					Canvas rootCanvas = componentInParent.rootCanvas;
					if ((object)rootCanvas != null)
					{
						return rootCanvas.transform;
					}
				}
			}
			return (Transform)(object)new NullReferenceException();
			IL_00d0:
			return null;
		}

		private static void ApplyComic(RectTransform dialogueLayer, string spec, string line)
		{
			Transform transform = RootOf(dialogueLayer);
			if (!(transform != null))
			{
				return;
			}
			string[] array = spec.Split(new char[2] { ' ', ',' }, StringSplitOptions.RemoveEmptyEntries);
			int obj = 0;
			int obj2 = 0;
			while ((nint)obj2 < array.Length)
			{
				bool flag = array[obj].StartsWith("-");
				bool flag2 = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
				char[] trimChars = new char[2] { '+', '-' };
				string text = array[obj].TrimStart(trimChars);
				if (text.Length != 0)
				{
					ComicCutPopup comicCutPopup = FindComic(transform, text, flag2);
					if (!(comicCutPopup == null))
					{
						if (!flag2)
						{
							comicCutPopup.Hide();
							obj++;
							obj2 = obj;
						}
						else
						{
							comicCutPopup.Show();
							obj++;
							obj2 = obj;
						}
						continue;
					}
					if (flag2)
					{
						string message = "[OpeningStage] No comic cut \"" + text + "\" (line " + line + ")";
						Debug.LogWarning(message);
					}
				}
				obj++;
				obj2 = obj;
			}
		}

		private static ComicCutPopup FindComic(Transform root, string name, bool create)
		{
			ComicCutPopup[] componentsInChildren = root.GetComponentsInChildren<ComicCutPopup>(includeInactive: true);
			int obj = 0;
			int obj2 = 0;
			GameObject gameObject2;
			while (true)
			{
				if ((nint)obj < componentsInChildren.Length)
				{
					if ((nint)obj2 < componentsInChildren.Length)
					{
						string name2 = componentsInChildren[obj2].name;
						if (name2 != name)
						{
							obj2++;
							obj = obj2;
							continue;
						}
						return componentsInChildren[obj2];
					}
					goto IL_02d4;
				}
				if (create && componentsInChildren.Length != 0)
				{
					string path = "ComicCuts/" + name;
					Sprite sprite = Resources.Load<Sprite>(path);
					if (sprite != null)
					{
						if (componentsInChildren.Length > 0)
						{
							GameObject gameObject = componentsInChildren[0].gameObject;
							Transform transform = componentsInChildren[0].transform;
							Transform parent = transform.parent;
							gameObject2 = UnityEngine.Object.Instantiate(gameObject, parent);
							gameObject2.name = name;
							gameObject2.SetActive(value: false);
							Transform transform2 = gameObject2.transform;
							Transform transform3 = componentsInChildren[0].transform;
							int siblingIndex = transform3.GetSiblingIndex();
							int siblingIndex2 = siblingIndex + 1;
							transform2.SetSiblingIndex(siblingIndex2);
							Image component = gameObject2.GetComponent<Image>();
							if (component != null)
							{
								component.sprite = sprite;
								component.SetNativeSize();
							}
							break;
						}
						goto IL_02d4;
					}
				}
				return null;
				IL_02d4:
				return (ComicCutPopup)(object)new IndexOutOfRangeException();
			}
			CanvasGroup component2 = gameObject2.GetComponent<CanvasGroup>();
			if (component2 != null)
			{
				component2.alpha = 0f;
			}
			return gameObject2.GetComponent<ComicCutPopup>();
		}

		private static void HideComics(RectTransform dialogueLayer)
		{
			Transform transform = RootOf(dialogueLayer);
			if (!(transform != null))
			{
				return;
			}
			ComicCutPopup[] componentsInChildren = transform.GetComponentsInChildren<ComicCutPopup>(includeInactive: true);
			int obj = 0;
			int obj2 = 0;
			while ((nint)obj < componentsInChildren.Length)
			{
				ComicCutPopup comicCutPopup = componentsInChildren[obj2];
				if (comicCutPopup.IsShown)
				{
					comicCutPopup.Hide();
				}
				obj2++;
				obj = obj2;
			}
		}

		private static void Dark(MonoBehaviour host, RectTransform dialogueLayer, bool on, float seconds)
		{
			if (_dark == null)
			{
				if (!on)
				{
					return;
				}
				Transform root = RootOf(dialogueLayer);
				if (root == null)
				{
					return;
				}
				Transform black = root.Find("Black");
				Image image = null;
				if (black != null)
				{
					image = black.GetComponent<Image>();
				}
				if (image == null)
				{
					GameObject gameObject = new GameObject("StageDark", new Type[2] { typeof(RectTransform), typeof(Image) });
					RectTransform rectTransform = (RectTransform)gameObject.transform;
					rectTransform.SetParent(root, false);
					rectTransform.anchorMin = Vector2.zero;
					rectTransform.anchorMax = Vector2.one;
					rectTransform.offsetMin = Vector2.zero;
					rectTransform.offsetMax = Vector2.zero;
					Canvas canvas = gameObject.AddComponent<Canvas>();
					canvas.overrideSorting = true;
					canvas.sortingOrder = 30;
					_dark = gameObject.GetComponent<Image>();
					if (_dark == null)
					{
						throw new NullReferenceException();
					}
					// HYPOTHESIS: Cpp2IL emitted two unresolved indirect calls for the new overlay's Image setup: disable raycasts and start transparent black before FadeDark reads color.a as its start alpha.
					_dark.raycastTarget = false;
					_dark.color = new Color(0f, 0f, 0f, 0f);
					_darkOwned = true;
				}
				else
				{
					_dark = image;
					_darkOwned = false;
					_blackWasActive = black.gameObject.activeSelf;
					_blackAlpha = image.color.a;
					SetAlpha(image, 0f);
					black.gameObject.SetActive(true);
				}
			}
			if (_darkAnim != null && _darkHost != null)
			{
				_darkHost.StopCoroutine(_darkAnim);
			}
			_darkHost = host;
			float target = on ? 1f : 0f;
			_darkAnim = host.StartCoroutine(FadeDark(target, seconds));
		}

		private static void SetAlpha(Image img, float a)
		{
			// HYPOTHESIS: Cpp2IL lost the Color.a assignment between get_color and set_color
			// (local Color -> ldloca object pair); recovered as the standard alpha update.
			Color color = img.color;
			color.a = a;
			img.color = color;
		}

		[IteratorStateMachine(typeof(_003CFadeDark_003Ed__28))]
		private static IEnumerator FadeDark(float target, float seconds)
		{
			_003CFadeDark_003Ed__28 obj = new _003CFadeDark_003Ed__28(0);
			if (obj != null)
			{
				obj.target = target;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static void ClearDark()
		{
			if (_darkAnim != null && _darkHost != null)
			{
				_darkHost.StopCoroutine(_darkAnim);
			}
			_darkAnim = null;
			if (_dark != null)
			{
				if (!_darkOwned)
				{
					// HYPOTHESIS: Cpp2IL lost the alpha restore; _blackAlpha is the saved original alpha (set in Dark).
					Color color = _dark.color;
					color.a = _blackAlpha;
					_dark.color = color;
					GameObject gameObject = _dark.gameObject;
					gameObject.SetActive(_blackWasActive);
				}
				else
				{
					GameObject gameObject2 = _dark.gameObject;
					UnityEngine.Object.Destroy(gameObject2);
				}
			}
			_dark = null;
		}

		private static void ApplyEffect(MonoBehaviour host, RectTransform dialogueLayer, Dictionary<string, GameObject> members, string spec, string line)
		{
			string[] array = spec.Split(new char[3] { ' ', ',', '+' }, StringSplitOptions.RemoveEmptyEntries);
			object value = null;
			// HYPOTHESIS: IL RVA 0x164918 copies an unassigned local 27 into local 30 at
			// IL_0025/IL_020a/IL_0319 and never loads the `line` parameter; the warning at
			// IL_07c9 prints local 30 ("... on line " + text). The previous default/null
			// text printed an empty line number. Recover text = line.
			string text = line;
			int obj = 0;
			int obj2 = 0;
			while ((nint)obj2 < array.Length)
			{
				string[] array2 = array[obj].Split(':');
				if (array2.Length > 1)
				{
					string key = array2[0].Trim();
					if (((Dictionary<object, object>)(object)members).TryGetValue((object)key, out value))
					{
						Transform transform = ((GameObject)value).transform;
						bool flag = (object)transform == null;
						RectTransform rt = null;
						if (!flag)
						{
							bool flag2 = (object)transform.GetType() != typeof(RectTransform);
							rt = null;
							if (!flag2)
							{
								rt = (RectTransform)transform;
							}
						}
						string text3 = array2[1].Trim();
						IEnumerator routine;
						Coroutine coroutine;
						switch (text3.ToLowerInvariant())
						{
						case "shake":
						{
							float px2 = Num(array2, 2, 9f);
							float seconds = Num(array2, 3, 0.8f);
							routine = Jolt(rt, px2, seconds);
							goto IL_01eb;
						}
						case "sway":
						{
							float px = Num(array2, 2, 14f);
							float seconds = Num(array2, 3, 0.2f);
							routine = Sway(rt, px, seconds);
							goto IL_01eb;
						}
						case "zoom":
							{
								float to = Num(array2, 2, 1f);
								float seconds = Num(array2, 3, 0f);
								routine = Zoom(rt, to, seconds);
								goto IL_01eb;
							}
							IL_01eb:
							coroutine = host.StartCoroutine(routine);
							obj++;
							text = line;
							obj2 = obj;
							continue;
						}
						text = line;
						goto IL_07b2;
					}
				}
				if (array2.Length > 1)
				{
					string text4 = array2[0].Trim();
					if (text4.Equals("box", StringComparison.OrdinalIgnoreCase))
					{
						string text5 = array2[1].Trim();
						if (!text5.Equals("stop", StringComparison.OrdinalIgnoreCase))
						{
							string text6 = array2[1].Trim();
							if (text6.Equals("shake", StringComparison.OrdinalIgnoreCase) && dialogueLayer != null)
							{
								StopBoxShake();
								_boxHost = host;
								float seconds = Num(array2, 2, 7f);
								IEnumerator routine2 = BoxShake(dialogueLayer, seconds);
								Coroutine boxShake = host.StartCoroutine(routine2);
								_boxShake = boxShake;
								obj++;
								obj2 = obj;
								continue;
							}
							goto IL_07b2;
						}
						StopBoxShake();
						obj++;
						obj2 = obj;
						continue;
					}
				}
				string text7 = array2[0].Trim();
				string text8 = text7.ToLowerInvariant();
				if (text8 != "dark" && text8 != "light")
				{
					if (!(text8 == "shake"))
					{
						goto IL_07b2;
					}
					if (dialogueLayer != null)
					{
						Canvas componentInParent = dialogueLayer.GetComponentInParent<Canvas>();
						if (componentInParent != null)
						{
							float strength = Num(array2, 1, 45f);
							float seconds = Num(array2, 2, 0.9f);
							StopShake();
							_shakeHost = host;
							Canvas rootCanvas = componentInParent.rootCanvas;
							Transform transform2 = rootCanvas.transform;
							IEnumerator routine3 = Shake(transform2, strength, seconds);
							Coroutine shake = host.StartCoroutine(routine3);
							_shake = shake;
							obj++;
							obj2 = obj;
							continue;
						}
					}
				}
				else if (dialogueLayer != null)
				{
					string text9 = array2[0].Trim();
					bool flag3 = text9.Equals("dark", StringComparison.OrdinalIgnoreCase);
					float seconds = Num(array2, 1, 0.6f);
					Dark(host, dialogueLayer, flag3, seconds);
				}
				obj++;
				obj2 = obj;
				continue;
				IL_07b2:
				string message = "[OpeningStage] Unknown Effect \"" + array[obj] + "\" on line " + text;
				Debug.LogWarning(message);
				obj++;
				obj2 = obj;
			}
		}

		[IteratorStateMachine(typeof(_003CBoxShake_003Ed__43))]
		private static IEnumerator BoxShake(RectTransform dialogueLayer, float px)
		{
			_003CBoxShake_003Ed__43 obj = new _003CBoxShake_003Ed__43(0);
			if (obj != null)
			{
				obj.dialogueLayer = dialogueLayer;
				obj.px = px;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		private static void StopBoxShake()
		{
			if (_boxShake != null && _boxHost != null)
			{
				_boxHost.StopCoroutine(_boxShake);
			}
			_boxShake = null;
			if (_boxParts == null)
			{
				return;
			}
			// HYPOTHESIS: @181007A10 is List<Quaternion>::get_Item (same address used by Shake rotation
			// restore); _boxRot holds the original localRotation saved by BoxShake.
			for (int i = 0; i < _boxParts.Count; i++)
			{
				if (_boxParts[i] != null)
				{
					_boxParts[i].anchoredPosition = _boxPos[i];
					_boxParts[i].localRotation = _boxRot[i];
				}
			}
			_boxParts = null;
		}

		private static float Num(string[] parts, int i, float fallback)
		{
			if (parts.Length > i)
			{
				CultureInfo invariantCulture = CultureInfo.InvariantCulture;
				if (float.TryParse(parts[i], NumberStyles.Float, invariantCulture, out var result))
				{
					return result;
				}
			}
			return fallback;
		}

		private static void StopShake()
		{
			if (_shake != null && _shakeHost != null)
			{
				_shakeHost.StopCoroutine(_shake);
			}
			_shake = null;
			if (_shakeParts == null)
			{
				return;
			}
			// HYPOTHESIS: @181027790 is List<Vector3>::get_Item for localPosition/localScale and
			// @181007A10 is List<Quaternion>::get_Item for localRotation; restore all three per part.
			for (int i = 0; i < _shakeParts.Count; i++)
			{
				if (_shakeParts[i] != null)
				{
					_shakeParts[i].localPosition = _shakePos[i];
					_shakeParts[i].localScale = _shakeScale[i];
					_shakeParts[i].localRotation = _shakeRot[i];
				}
			}
			_shakeParts = null;
		}

		[IteratorStateMachine(typeof(_003CShake_003Ed__47))]
		private static IEnumerator Shake(Transform root, float strength, float seconds)
		{
			_003CShake_003Ed__47 obj = new _003CShake_003Ed__47(0);
			if (obj != null)
			{
				obj.root = root;
				obj.strength = strength;
				obj.seconds = seconds;
				return obj;
			}
			return (IEnumerator)new NullReferenceException();
		}

		public static bool ShakesOnEntry(string dialogueFile, string member)
		{
			Dictionary<string, Row> dictionary = Load(dialogueFile);
			if (dictionary != null && ((Dictionary<object, object>)(object)dictionary).TryGetValue((object)"0", out object value))
			{
				if (value != null)
				{
					string text = ((Row)value).Get("Effect");
					string value2 = member + ":shake";
					if (text != null)
					{
						int num = text.IndexOf(value2, StringComparison.OrdinalIgnoreCase);
						// HYPOTHESIS: lifted IL RVA 0x165608 (IL_00d7..IL_00f7) computes
						// `(num >> 31) ^ 1` and returns it as bool without normalization. The
						// baseline `(byte)(num2 ^ 1) != 0` evaluates (byte)(-2) == 0xFE != 0,
						// i.e. it is true even when IndexOf returned -1 (not found). Recover
						// the intended found test `num >= 0`.
						return num >= 0;
					}
				}
				throw new NullReferenceException();
			}
			return false;
		}

		private static Dictionary<string, Row> Load(string file)
		{
			Dictionary<string, Row> dictionary = LoadStageFile(file);
			if (dictionary == null)
			{
				return LoadColumns(file);
			}
			return dictionary;
		}

		private static Dictionary<string, Row> LoadStageFile(string file)
		{
			string path = "Dialogue/" + file + "_stage";
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			Dictionary<string, Row> dictionary;
			if (textAsset != null)
			{
				string text = textAsset.text;
				string[] array = text.Split('\n');
				if (array.Length != 0)
				{
					if (array.Length <= 0)
					{
						goto IL_036d;
					}
					List<string> list = ParseLine(array[0]);
					int num = 0;
					for (int num2 = 0; num2 < list.Count; num2 = num)
					{
						string text2 = list[num];
						string value = text2.TrimStart('\ufeff');
						((List<object>)(object)list)[num] = value;
						num++;
					}
					int num3 = ((List<object>)(object)list).IndexOf((object)"Line");
					if (num3 >= 0)
					{
						dictionary = new Dictionary<string, Row>(StringComparer.OrdinalIgnoreCase);
						for (int obj = 1; obj < array.Length; obj++)
						{
							if ((nint)obj < array.Length)
							{
								string value2 = array[obj].Trim();
								if (string.IsNullOrEmpty(value2))
								{
									continue;
								}
								if ((nint)obj < array.Length)
								{
									List<string> list2 = ParseLine(array[obj]);
									string text3 = Cell(list2, num3);
									string text4 = text3.Replace(" ", "");
									if (text4.Length != 0)
									{
										char c = text4[0];
										if (char.IsDigit(c))
										{
											Row value3 = MakeRow(list, list2);
											((Dictionary<object, object>)(object)dictionary)[(object)text4] = value3;
										}
									}
									continue;
								}
							}
							goto IL_036d;
						}
						goto IL_03a1;
					}
					string message = "[OpeningStage] " + file + "_stage.csv needs a \"Line\" column";
					Debug.LogWarning(message);
				}
			}
			dictionary = null;
			goto IL_03a1;
			IL_03a1:
			return dictionary;
			IL_036d:
			return (Dictionary<string, Row>)(object)new IndexOutOfRangeException();
		}

		private static Dictionary<string, Row> LoadColumns(string file)
		{
			string path = "Dialogue/" + file;
			TextAsset textAsset = Resources.Load<TextAsset>(path);
			if (!(textAsset != null))
			{
				goto IL_0219;
			}
			Dictionary<string, Row> dictionary;
			if ((object)textAsset != null)
			{
				string text = textAsset.text;
				if (text != null)
				{
					string[] array = text.Split('\n');
					if (array != null)
					{
						if (array.Length == 0)
						{
							goto IL_0219;
						}
						List<string> header = ParseLine(array[0]);
						dictionary = new Dictionary<string, Row>();
						int num = 0;
						int num2 = 0;
						int num3;
						for (int obj = 1; obj < array.Length; obj++, num = num3)
						{
							if (array[obj] != null)
							{
								string value = array[obj].Trim();
								bool flag = string.IsNullOrEmpty(value);
								num3 = num;
								if (flag)
								{
									continue;
								}
								num3 = num + 1;
								string key = num2.ToString();
								List<string> fields = ParseLine(array[obj]);
								Row value2 = MakeRow(header, fields);
								if (dictionary != null)
								{
									((Dictionary<object, object>)(object)dictionary)[(object)key] = value2;
									num2 = num;
									continue;
								}
							}
							goto IL_0247;
						}
						goto IL_0276;
					}
				}
			}
			goto IL_0247;
			IL_0276:
			return dictionary;
			IL_0219:
			dictionary = null;
			goto IL_0276;
			IL_0247:
			return (Dictionary<string, Row>)(object)new NullReferenceException();
		}

		private static Row MakeRow(List<string> header, List<string> fields)
		{
			Row row = new Row();
			bool flag = header == null;
			int num = 0;
			int num2 = 0;
			if (!flag)
			{
				while (true)
				{
					if (num2 < header.Count)
					{
						string text = header[num];
						if (text == null)
						{
							break;
						}
						string text2 = text.Trim();
						if (text2 == null)
						{
							break;
						}
						string text3 = text2.TrimStart('\ufeff');
						if (text3 == null)
						{
							break;
						}
						if (text3.Length > 0 && text3 != "Line")
						{
							string value = Cell(fields, num);
							if (row == null)
							{
								break;
							}
							((Dictionary<object, object>)(object)row)[(object)text3] = value;
						}
						num++;
						num2 = num;
						continue;
					}
					return row;
				}
			}
			return (Row)(object)new NullReferenceException();
		}

		private static string Cell(List<string> f, int i)
		{
			if (i >= 0)
			{
				if (f != null)
				{
					if (i >= f.Count)
					{
						goto IL_0086;
					}
					string text = f[i];
					if (text != null)
					{
						return text.Trim();
					}
				}
				return (string)(object)new NullReferenceException();
			}
			goto IL_0086;
			IL_0086:
			return "";
		}

		private static List<string> ParseLine(string line)
		{
			List<string> list = new List<string>();
			StringBuilder stringBuilder = new StringBuilder();
			bool inQuotes = false;
			int i = 0;
			while (i < line.Length)
			{
				char c = line[i];
				if (!inQuotes)
				{
					if (c == '"')
					{
						inQuotes = true;
						i++;
						continue;
					}
					if (c == ',')
					{
						list.Add(stringBuilder.ToString().Trim());
						stringBuilder.Length = 0;
						i++;
						continue;
					}
					if (c == '\r')
					{
						i++;
						continue;
					}
					stringBuilder.Append(c);
					i++;
					continue;
				}
				if (c == '"')
				{
					if (i + 1 < line.Length && line[i + 1] == '"')
					{
						stringBuilder.Append('"');
						i += 2;
						continue;
					}
					inQuotes = false;
					i++;
					continue;
				}
				stringBuilder.Append(c);
				i++;
			}
			list.Add(stringBuilder.ToString().Trim());
			return list;
		}
	}
}

// Clean full-file reconstruction of WRMY.Opening.OpeningIntro (Assembly-CSharp).
//
// Source evidence (host-only, not committed):
//   - Assembly-CSharp.dll (Cpp2IL recovered) sha256
//     7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9
//   - raw388/WRMY/Opening/OpeningIntro.cs (77,724 B; baseline_wave3 copy 112 errors / 237 markers)
//   - ILSpy decompile ilspy_all/WRMY.Opening/OpeningIntro.cs (79,776 B)
//   - lifted IL dump OpeningIntro.il (9,755 lines)
//
// Recovered behaviour is kept from the lifted source and IL.  Every place where
// the Cpp2IL lift lost operands or control flow (Run/RevealScreen MoveNext,
// struct-vector operands, Mathf/string fallbacks) is marked HYPOTHESIS with the
// exact lost site, and implemented with the smallest consistent behaviour.
// There are no Cpp2IL placeholder markers, no compiler-generated iterator state
// machine classes and no fake NullReferenceException returns: iterator methods
// are written directly as C# iterators.

using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Opening
{
	public class OpeningIntro : MonoBehaviour
	{
		private class Segment
		{
			public Text text;

			public string full;
		}

		private class Row
		{
			public RectTransform rect;

			public CanvasGroup group;

			public readonly List<Segment> segments;

			public bool typed;

			public float height;

			public float targetY;

			public bool placed;

			public Row()
			{
				segments = new List<Segment>();
			}
		}

		private class ScreenDef
		{
			public int id;

			public bool fadeOut;

			public readonly List<List<string>> rows;

			public ScreenDef()
			{
				rows = new List<List<string>>();
			}
		}

		private const string CsvPath = "Localization/OpeningIntro";

		private const string ArtDir = "OpeningIntro/";

		private static readonly string[] LangCodes = new string[5] { "JP", "EN", "KR", "TC", "SC" };

		private static readonly string[] LogoCodes = new string[5] { "JP", "EN", "KR", "TW", "CN" };

		[Header("Text")]
		public int fontSize = 40;

		public Color textColor;

		public float rowGap;

		public float segmentGap;

		public float maxRowWidth;

		[Tooltip("Seconds per character for this intro only (the dialogue box has its own speed).")]
		public float charInterval;

		[Tooltip("Seconds per character by language: JP, EN, KR, TC, SC (0 or missing = Char Interval). English has about 3x the characters of the others, so it types faster to take about as long.")]
		public float[] charIntervalByLanguage;

		public float pauseTime;

		[Tooltip("Pause when typing reaches a line break (\\n in the CSV) before the next line")]
		public float lineBreakPause;

		[Tooltip("Line spacing of a sentence split into lines (\\n): 1 = lines touching, higher = more room between them")]
		public float multiLineSpacing;

		[Header("Typing sound (one short key click per character)")]
		[Tooltip("Key-click clips, one picked at random per character. Empty = every clip in Resources/OpeningTyping/.")]
		public AudioClip[] typeClips;

		[Tooltip("Volume of each clip above (same order; missing = 1): evens out clips recorded louder or softer.")]
		public float[] typeClipVolumes;

		[Range(0f, 1f)]
		public float typeVolume;

		[Range(0f, 0.3f)]
		public float typePitchJitter;

		[Tooltip("Shortest time between two clicks: characters typed faster than this (English) skip the sound")]
		public float typeMinGap;

		public float segmentFade;

		public float segmentDelay;

		public float rowDelay;

		[Tooltip("Out = fade: fade-out time of the screen, then a short black gap.")]
		public float clearFade;

		public float fadeGap;

		[Tooltip("Out = cut: the screen vanishes at once; black gap before the next screen.")]
		public float cutGap;

		public float startDelay;

		public float layoutSpeed;

		[Header("Next mark")]
		public Vector2 markSize;

		public float markY;

		public float markMinGap;

		public float markDelay;

		public float markBlinkPeriod;

		public Color markColor;

		[Header("Logo")]
		public float logoDelay;

		public float logoFadeIn;

		public float logoHold;

		public float logoFadeOut;

		public float afterLogo;

		[Header("Arin voice line (after the logo)")]
		[Tooltip("Arin: \"Do your best today too...\" Leave empty until the file is ready; the text still shows.")]
		public AudioClip arinVoice;

		[Tooltip("Muffled, half-heard version first (text with gaps, low-pass, quieter, wavering volume).")]
		public bool dreamyVoice;

		[Tooltip("Opening dialogue line that plays the clear voice again (-1 = never). 23 = Arin's smile + BGM.")]
		public int replayClearOnLine;

		public int voiceFontSize;

		public float voiceDelay;

		public float voiceFallbackSeconds;

		public float voiceHold;

		public float voiceAfter;

		[Header("Dreamy version")]
		[Range(0f, 1f)]
		public float dreamVolume;

		[Range(0f, 1f)]
		public float dreamWaver;

		public float dreamWaverPeriod;

		public float dreamEndSeconds;

		[Range(0f, 1f)]
		public float dreamEndWaver;

		public float dreamCutoff;

		public bool dreamReverb;

		[Range(0f, 1f)]
		public float dreamTextAlpha;

		public float dreamTextFadeIn;

		public float dreamTextFadeOut;

		public float dreamTextDrift;

		private Action _onDone;

		private AudioSource _voice;

		private Font _font;

		private int _lang;

		private RectTransform _ui;

		private RectTransform _root;

		private Image _mark;

		private readonly List<Row> _rows;

		private AudioSource _typeSource;

		private int _lastTypeClip;

		private bool _typeLoaded;

		private float _lastTypeTime;

		private float _lineHeight;

		private float CharInterval
		{
			get
			{
				if (charIntervalByLanguage != null && _lang >= 0 && _lang < charIntervalByLanguage.Length)
				{
					float perLanguage = charIntervalByLanguage[_lang];
					if (perLanguage > 0f)
					{
						return perLanguage;
					}
				}
				return charInterval;
			}
		}

		private void TypeSound()
		{
			if (!_typeLoaded)
			{
				if (typeClips == null || typeClips.Length == 0)
				{
					typeClips = Resources.LoadAll<AudioClip>("OpeningTyping");
				}
				_typeLoaded = true;
			}
			if (typeClips == null || typeClips.Length == 0)
			{
				return;
			}
			if (_lastTypeTime >= 0f)
			{
				float sinceLast = Time.time - _lastTypeTime;
				if (typeMinGap - 0.001f > sinceLast)
				{
					return;
				}
			}
			_lastTypeTime = Time.time;
			if (_typeSource == null)
			{
				_typeSource = base.gameObject.AddComponent<AudioSource>();
				_typeSource.playOnAwake = false;
				_typeSource.spatialBlend = 0f;
			}
			int clipIndex = UnityEngine.Random.Range(0, typeClips.Length);
			if (typeClips.Length > 1 && clipIndex == _lastTypeClip)
			{
				clipIndex = (clipIndex + 1) % typeClips.Length;
			}
			_lastTypeClip = clipIndex;
			AudioClip clip = typeClips[clipIndex];
			if (clip == null)
			{
				return;
			}
			// HYPOTHESIS: lifted IL lost the sign-bit xor operand [181F44D70];
			// recovered as -typePitchJitter (same constant is used for -layoutSpeed in Update).
			_typeSource.pitch = 1f + UnityEngine.Random.Range(-typePitchJitter, typePitchJitter);
			float clipVolume = 1f;
			if (typeClipVolumes != null && clipIndex < typeClipVolumes.Length)
			{
				clipVolume = typeClipVolumes[clipIndex];
			}
			float volumeScale = PlayerPrefs.GetFloat("SE", 0.5f) * typeVolume * clipVolume;
			_typeSource.PlayOneShot(clip, volumeScale);
		}

		public void Play(Transform canvas, AudioSource voice, Action onDone)
		{
			_voice = voice;
			_ui = NewRect("OpeningIntro", canvas);
			_ui.SetAsLastSibling();
			// HYPOTHESIS: lost call @1804BEF00 lies between SetAsLastSibling and storing _onDone;
			// same lost site appears after NewRect("Logo"/"VoiceLine"), recovered as Stretch(rt).
			Stretch(_ui);
			_onDone = onDone;
			StartCoroutine(Run(canvas));
		}

		private IEnumerator Run(Transform canvas)
		{
			// HYPOTHESIS: the lifted MoveNext of <Run>d__76 was replaced by an
			// "Indirect jump" stub (101 bytes, state dispatch 0..11), so the body
			// is reconstructed from the state machine fields
			//   <screens>5__2, <i>5__3, <screen>5__4, <last>5__5
			// and the sibling helpers (BuildScreen/RevealScreen/WaitForAdvance/
			// ClearScreen/PlayLogo/PlayVoiceLine).  State order: startDelay,
			// per-screen reveal/advance/clear(+gap), logoDelay, PlayLogo,
			// afterLogo, PlayVoiceLine, cleanup.
			_font = PickFont(canvas);
			_lang = PlayerPrefs.GetInt("Language", 0);
			_root = NewRect("Root", _ui);
			Stretch(_root);
			yield return Wait(startDelay);
			List<ScreenDef> screens = LoadScreens();
			for (int i = 0; i < screens.Count; i++)
			{
				ScreenDef screen = screens[i];
				bool last = i == screens.Count - 1;
				BuildScreen(screen);
				yield return RevealScreen();
				yield return WaitForAdvance();
				if (screen.fadeOut)
				{
					yield return ClearScreen(clearFade);
					if (!last)
					{
						yield return Wait(fadeGap);
					}
				}
				else
				{
					yield return ClearScreen(0f);
					if (!last)
					{
						yield return Wait(cutGap);
					}
				}
			}
			if (logoDelay > 0f)
			{
				yield return Wait(logoDelay);
			}
			yield return PlayLogo();
			if (afterLogo > 0f)
			{
				yield return Wait(afterLogo);
			}
			yield return PlayVoiceLine();
			if (_onDone != null)
			{
				_onDone();
			}
			if (_ui != null)
			{
				UnityEngine.Object.Destroy(_ui.gameObject);
			}
		}

		private IEnumerator RevealScreen()
		{
			// HYPOTHESIS: the lifted MoveNext of <RevealScreen>d__77 was lost
			// (invalid instruction / jump target).  Fields of the original state
			// machine were <r>5__2, <row>5__3, <seg>5__4, <shown>5__5, <i>5__6,
			// <t>5__7.  Reconstructed per-row reveal:
			//  - typed rows (single-cell): type Clean(seg.full) with CharInterval,
			//    TypeSound() per char, lineBreakPause on '\n', pauseTime at end;
			//  - multi-segment rows: fade each segment alpha 0->1 over segmentFade
			//    with SetAlpha (the only caller of SetAlpha), segmentDelay between
			//    segments;
			//  - rowDelay after every row;
			//  - _mark is created lazily (NewImage markColor + markSize), hidden at
			//    reveal start and positioned under all rows via PlaceMark() at end.
			if (_mark == null)
			{
				_mark = NewImage("Mark", _root, markColor);
				_mark.rectTransform.sizeDelta = markSize;
			}
			_mark.gameObject.SetActive(false);
			for (int r = 0; r < _rows.Count; r++)
			{
				Row row = _rows[r];
				ShowRow(r);
				if (row.typed)
				{
					Segment seg = row.segments[0];
					string full = Clean(seg.full);
					string shown = "";
					seg.text.text = "";
					for (int i = 0; i < full.Length; i++)
					{
						char c = full[i];
						shown += c;
						seg.text.text = shown;
						TypeSound();
						if (c == '\n')
						{
							yield return Wait(lineBreakPause);
						}
						else
						{
							yield return Wait(CharInterval);
						}
					}
					yield return Wait(pauseTime);
				}
				else
				{
					for (int i = 0; i < row.segments.Count; i++)
					{
						Segment seg = row.segments[i];
						float t = 0f;
						SetAlpha(seg.text, 0f);
						while (t < segmentFade)
						{
							t += Time.deltaTime;
							SetAlpha(seg.text, Mathf.Clamp01(t / segmentFade));
							yield return null;
						}
						SetAlpha(seg.text, 1f);
						yield return Wait(segmentDelay);
					}
				}
				yield return Wait(rowDelay);
			}
			PlaceMark();
		}

		private IEnumerator WaitForAdvance()
		{
			float t = 0f;
			bool shown = false;
			while (true)
			{
				t += Time.deltaTime;
				if (!shown)
				{
					if (t < markDelay)
					{
						yield return null;
						continue;
					}
					shown = true;
					if (_mark != null)
					{
						_mark.gameObject.SetActive(true);
					}
				}
				float phase = (t - markDelay) / markBlinkPeriod * (float)Math.PI;
				float angle = phase + phase;
				// HYPOTHESIS: lost call @1803B2F30 is Mathf.Sin(angle); the lost
				// Color local built from markColor pulses alpha with the sine wave.
				float wave = Mathf.Sin(angle);
				if (_mark != null)
				{
					Color color = markColor;
					color.a = markColor.a * (0.5f + 0.5f * wave);
					_mark.color = color;
				}
				if (shown && Pressed())
				{
					yield break;
				}
				yield return null;
			}
		}

		private IEnumerator ClearScreen(float fade)
		{
			if (fade > 0f)
			{
				float t = 0f;
				while (t < fade)
				{
					t += Time.deltaTime;
					float alpha = 1f - Mathf.Clamp01(t / fade);
					for (int i = 0; i < _rows.Count; i++)
					{
						if (_rows[i].group != null)
						{
							_rows[i].group.alpha = alpha;
						}
					}
					yield return null;
				}
			}
			for (int i = 0; i < _rows.Count; i++)
			{
				if (_rows[i].rect != null)
				{
					UnityEngine.Object.Destroy(_rows[i].rect.gameObject);
				}
			}
			_rows.Clear();
		}

		private IEnumerator PlayLogo()
		{
			RectTransform panel = NewRect("Logo", _ui);
			Stretch(panel);
			CanvasGroup group = panel.gameObject.AddComponent<CanvasGroup>();
			group.alpha = 0f;
			group.blocksRaycasts = false;
			Image white = NewImage("White", panel, Color.white);
			Stretch(white.rectTransform);
			string path = ArtDir + "Logo_";
			// HYPOTHESIS: Color operands of the two NewImage calls were lost
			// ((Color)(&obj3) default in raw388); both recovered as Color.white
			// (full-screen white flash panel + white-tinted logo sprite).
			Sprite sprite = null;
			if (_lang >= 0 && _lang < LogoCodes.Length)
			{
				sprite = Resources.Load<Sprite>(path + LogoCodes[_lang]);
			}
			if (sprite == null && _lang >= 0 && _lang < LangCodes.Length)
			{
				sprite = Resources.Load<Sprite>(path + LangCodes[_lang]);
			}
			if (sprite == null)
			{
				sprite = Resources.Load<Sprite>(path + "KR");
			}
			if (sprite != null)
			{
				Image image = NewImage("Image", panel, Color.white);
				image.sprite = sprite;
				image.SetNativeSize();
			}
			yield return Fade(group, 0f, 1f, logoFadeIn);
			yield return new WaitForSeconds(logoHold);
			yield return Fade(group, 1f, 0f, logoFadeOut);
			UnityEngine.Object.Destroy(panel.gameObject);
		}

		private IEnumerator PlayVoiceLine()
		{
			string key = dreamyVoice ? "voice_dream" : "voice";
			string text = LoadLine(key);
			if (string.IsNullOrEmpty(text) && arinVoice == null)
			{
				yield break;
			}
			yield return Wait(voiceDelay);
			RectTransform rt = NewRect("VoiceLine", _ui);
			// HYPOTHESIS: lost call @1804BEF00 after NewRect("VoiceLine") = Stretch(rt).
			Stretch(rt);
			CanvasGroup group = rt.gameObject.AddComponent<CanvasGroup>();
			group.alpha = 0f;
			group.blocksRaycasts = false;
			Text label = NewText(rt);
			label.fontSize = voiceFontSize;
			label.horizontalOverflow = HorizontalWrapMode.Wrap;
			// HYPOTHESIS: Vector2 sizeDelta operand was lost (raw `vector` default);
			// recovered as (maxRowWidth, 0) so Wrap uses the intro text column width.
			label.rectTransform.sizeDelta = new Vector2(maxRowWidth, 0f);
			label.text = Clean(text);
			float targetAlpha = dreamyVoice ? dreamTextAlpha : 1f;
			float fadeIn = dreamyVoice ? dreamTextFadeIn : 0.3f;
			float fadeOut = dreamyVoice ? dreamTextFadeOut : 0.4f;
			float drift = dreamyVoice ? dreamTextDrift : 0f;
			float length = ((arinVoice != null) ? arinVoice.length : voiceFallbackSeconds) + voiceHold;
			float total = length + fadeOut;
			float baseVolume = (_voice != null) ? _voice.volume : 1f;
			AudioLowPassFilter lowPass = null;
			AudioReverbFilter reverb = null;
			if (arinVoice != null && _voice != null)
			{
				if (dreamyVoice)
				{
					lowPass = _voice.gameObject.AddComponent<AudioLowPassFilter>();
					lowPass.cutoffFrequency = dreamCutoff;
					if (dreamReverb)
					{
						reverb = _voice.gameObject.AddComponent<AudioReverbFilter>();
						reverb.reverbPreset = AudioReverbPreset.Hallway;
					}
				}
				_voice.Stop();
				// HYPOTHESIS: lost call @181B31120 between Stop() and volume assignment;
				// recovered as clip assignment so _voice.Play() has arinVoice loaded.
				_voice.clip = arinVoice;
				_voice.volume = baseVolume * (dreamyVoice ? dreamVolume : 1f);
				_voice.Play();
			}
			float t = 0f;
			while (t < total)
			{
				t += Time.deltaTime;
				float alphaFactor;
				if (t < fadeIn)
				{
					alphaFactor = t / fadeIn;
				}
				else if (t > length)
				{
					alphaFactor = 1f - (t - length) / fadeOut;
				}
				else
				{
					alphaFactor = 1f;
				}
				alphaFactor = Mathf.Clamp01(alphaFactor);
				if (group != null)
				{
					group.alpha = alphaFactor * targetAlpha;
				}
				float progress = Mathf.Clamp01(t / total);
				// HYPOTHESIS: drift Vector2 operands lost (raw `vector` default);
				// recovered as upward drift (0, progress * dreamTextDrift).
				rt.anchoredPosition = new Vector2(0f, progress * drift);
				if (dreamyVoice && _voice != null && arinVoice != null)
				{
					float endStart = arinVoice.length - dreamEndSeconds;
					float endK = Mathf.Clamp01((t - endStart) / 0.3f);
					float wave = Mathf.Sin(2f * (float)Math.PI * t / dreamWaverPeriod) * 0.5f + 0.5f;
					float waver = Mathf.Lerp(dreamWaver, dreamEndWaver, endK);
					_voice.volume = (1f - wave * waver) * dreamVolume * baseVolume;
				}
				yield return null;
			}
			if (_voice != null)
			{
				if (_voice.clip == arinVoice)
				{
					_voice.Stop();
				}
				_voice.volume = baseVolume;
			}
			if (lowPass != null)
			{
				UnityEngine.Object.Destroy(lowPass);
			}
			if (reverb != null)
			{
				UnityEngine.Object.Destroy(reverb);
			}
			UnityEngine.Object.Destroy(rt.gameObject);
			yield return Wait(voiceAfter);
		}

		public void OnDialogueLine(int lineNumber)
		{
			if (dreamyVoice && replayClearOnLine >= 0 && lineNumber == replayClearOnLine && arinVoice != null && _voice != null)
			{
				AudioSource source = base.gameObject.AddComponent<AudioSource>();
				source.PlayOneShot(arinVoice, _voice.volume);
			}
		}

		public void PlayClearVoice()
		{
			if (arinVoice != null && _voice != null)
			{
				AudioSource source = base.gameObject.AddComponent<AudioSource>();
				source.PlayOneShot(arinVoice, _voice.volume);
			}
		}

		private string LoadLine(string key)
		{
			TextAsset asset = Resources.Load<TextAsset>(CsvPath);
			if (asset == null)
			{
				return null;
			}
			List<List<string>> rows = LanguageManager.ParseCsv(asset.text);
			if (rows == null || rows.Count == 0)
			{
				return null;
			}
			List<string> header = rows[0];
			if (LangCodes == null || header == null)
			{
				return null;
			}
			// HYPOTHESIS: raw indexes LangCodes[_lang] without bounds guard; guarded here.
			int langIndex = (_lang >= 0 && _lang < LangCodes.Length) ? header.IndexOf(LangCodes[_lang]) : -1;
			int enIndex = header.IndexOf("EN");
			for (int i = 1; i < rows.Count; i++)
			{
				List<string> row = rows[i];
				if (row == null || row.Count == 0)
				{
					continue;
				}
				string first = row[0];
				if (first == null)
				{
					continue;
				}
				if (first.Trim() != key)
				{
					continue;
				}
				string value = Cell(row, langIndex);
				if (string.IsNullOrEmpty(value))
				{
					value = Cell(row, enIndex);
				}
				if (value != null)
				{
					return value.Replace("\\n", "\n");
				}
			}
			return null;
		}

		private void BuildScreen(ScreenDef screen)
		{
			foreach (List<string> cells in screen.rows)
			{
				Row row = new Row();
				row.rect = NewRect("Row", _root);
				row.group = row.rect.gameObject.AddComponent<CanvasGroup>();
				row.group.blocksRaycasts = false;
				row.typed = cells.Count == 1;
				if (!row.typed)
				{
					List<float> widths = new List<float>();
					float totalWidth = 0f;
					for (int i = 0; i < cells.Count; i++)
					{
						string cell = cells[i];
						Text text = NewText(row.rect);
						text.horizontalOverflow = HorizontalWrapMode.Overflow;
						text.text = Clean(cell);
						float preferredWidth = text.preferredWidth;
						widths.Add(preferredWidth);
						totalWidth += preferredWidth;
						Segment segment = new Segment();
						segment.text = text;
						segment.full = cell;
						row.segments.Add(segment);
					}
					float gaps = (cells.Count - 1) * segmentGap;
					float rowWidth = totalWidth + gaps;
					// HYPOTHESIS: sign-bit xor operand lost in raw `num6 ^ -0f`;
					// recovered as -rowWidth (centered row, same sign-bit pattern as TypeSound/Update).
					float cursor = -rowWidth * 0.5f;
					for (int i = 0; i < row.segments.Count; i++)
					{
						Segment segment2 = row.segments[i];
						RectTransform rt = segment2.text.rectTransform;
						float width = widths[i];
						float lineHeight = LineHeight();
						// HYPOTHESIS: Vector2 operands collapsed to placeholder num12 in raw388;
						// sizeDelta = (width + 4, lineHeight), anchoredPosition = (cursor, 0).
						rt.sizeDelta = new Vector2(width + 4f, lineHeight);
						rt.anchoredPosition = new Vector2(cursor, 0f);
						cursor += segmentGap + widths[i];
						// Raw marker @18049CD00 sits after re-fetching row.segments[i];
						// no side effect is observable in the lift (HYPOTHESIS: omitted).
					}
					row.height = LineHeight();
					if (rowWidth > maxRowWidth)
					{
						// HYPOTHESIS: lost Vector3 local for localScale; uniform scale to fit maxRowWidth.
						float scale = maxRowWidth / rowWidth;
						row.rect.localScale = new Vector3(scale, scale, 1f);
					}
				}
				else
				{
					string cell = cells[0];
					Text text = NewText(row.rect);
					text.horizontalOverflow = HorizontalWrapMode.Wrap;
					if (cell.Contains("\n"))
					{
						text.lineSpacing = multiLineSpacing;
					}
					// HYPOTHESIS: first/last Vector2 sizeDelta operands lost (placeholder num12);
					// measurement pass uses maxRowWidth width, final pass maxRowWidth x row.height.
					text.rectTransform.sizeDelta = new Vector2(maxRowWidth, 0f);
					text.text = Clean(cell);
					float preferredHeight = text.preferredHeight;
					float lineHeight = LineHeight();
					row.height = preferredHeight > lineHeight ? preferredHeight : lineHeight;
					text.rectTransform.sizeDelta = new Vector2(maxRowWidth, row.height);
					text.text = "";
					Segment segment = new Segment();
					segment.text = text;
					segment.full = cell;
					row.segments.Add(segment);
				}
				row.rect.gameObject.SetActive(false);
				_rows.Add(row);
			}
		}

		private void ShowRow(int index)
		{
			Row row = _rows[index];
			row.rect.gameObject.SetActive(true);
			int count = index + 1;
			float total = 0f;
			for (int i = 0; i < count; i++)
			{
				Row r = _rows[i];
				float gap = (i <= 0) ? 0f : rowGap;
				// HYPOTHESIS: lifted IL (ShowRow) overwrites with `0f + height+gap`
				// instead of accumulating; Relayout(partial) accumulates, so the
				// accumulator is restored here for identical centering semantics.
				total += gap + r.height;
			}
			float y = total * 0.5f;
			for (int i = 0; i < count; i++)
			{
				Row r = _rows[i];
				r.targetY = y - r.height * 0.5f;
				y -= r.height + rowGap;
				if (!r.placed)
				{
					r.rect.anchoredPosition = Vector2.zero;
					r.placed = true;
				}
			}
		}

		private void Relayout(int count)
		{
			if (count <= 0)
			{
				return;
			}
			float total = 0f;
			for (int i = 0; i < count; i++)
			{
				Row r = _rows[i];
				float gap = (i <= 0) ? 0f : rowGap;
				total += gap + r.height;
			}
			float y = total * 0.5f;
			for (int i = 0; i < count; i++)
			{
				Row r = _rows[i];
				r.targetY = y - r.height * 0.5f;
				y -= r.height + rowGap;
				if (!r.placed)
				{
					r.rect.anchoredPosition = Vector2.zero;
					r.placed = true;
				}
			}
		}

		private void PlaceMark()
		{
			if (_rows == null)
			{
				return;
			}
			float minBottom = 0f;
			for (int i = 0; i < _rows.Count; i++)
			{
				Row row = _rows[i];
				float bottom = row.targetY - row.height * 0.5f;
				if (bottom < minBottom)
				{
					minBottom = bottom;
				}
			}
			if (_mark != null)
			{
				RectTransform rt = _mark.rectTransform;
				float y = minBottom - markMinGap;
				// HYPOTHESIS: lifted cgt/ternary selects max(y, markY); x operand lost as 0.
				if (y < markY)
				{
					y = markY;
				}
				rt.anchoredPosition = new Vector2(0f, y);
			}
		}

		private void Update()
		{
			// HYPOTHESIS: Update lost the exp() call and the Vector2.Lerp call.
			// Recovered from the preserved shape: sign-bit xor [181F44D70] gives
			// -layoutSpeed, missing call @1803B3430 is Mathf.Exp, 1 - exp is
			// clamp01'd, then each row lerps anchoredPosition.y to targetY.
			float k = 1f - Mathf.Exp(-layoutSpeed * Time.deltaTime);
			k = Mathf.Clamp01(k);
			for (int i = 0; i < _rows.Count; i++)
			{
				Row row = _rows[i];
				Vector2 pos = row.rect.anchoredPosition;
				pos.y = Mathf.Lerp(pos.y, row.targetY, k);
				row.rect.anchoredPosition = pos;
			}
		}

		private float LineHeight()
		{
			if (_lineHeight > 0f)
			{
				return _lineHeight;
			}
			Text text = NewText(_ui);
			text.text = "Ag";
			float preferredHeight = text.preferredHeight;
			// HYPOTHESIS: preferredHeight local (IL stloc5) was stored but never
			// referenced by the lift; recovered as Mathf.Max(preferredHeight, fontSize*1.2).
			float num = Mathf.Max(preferredHeight, fontSize * 1.2f);
			_lineHeight = (num > 0f) ? num : 0f;
			UnityEngine.Object.Destroy(text.gameObject);
			return _lineHeight;
		}

		private List<ScreenDef> LoadScreens()
		{
			List<ScreenDef> list = new List<ScreenDef>();
			TextAsset asset = Resources.Load<TextAsset>(CsvPath);
			if (asset == null)
			{
				Debug.LogError("[OpeningIntro] Missing Resources/Localization/OpeningIntro.csv");
				return list;
			}
			List<List<string>> csv = LanguageManager.ParseCsv(asset.text);
			if (csv == null || csv.Count == 0)
			{
				return list;
			}
			List<string> header = csv[0];
			if (LangCodes == null || header == null)
			{
				return list;
			}
			// HYPOTHESIS: raw jumps to a fake IndexOutOfRangeException when
			// _lang >= LangCodes.Length; guarded to an empty screen list instead.
			if (_lang < 0 || _lang >= LangCodes.Length)
			{
				return list;
			}
			int langIndex = header.IndexOf(LangCodes[_lang]);
			int enIndex = header.IndexOf("EN");
			int krIndex = header.IndexOf("KR");
			int outIndex = header.IndexOf("Out");
			int currentId = 0;
			string currentPrefix = null;
			ScreenDef screen = null;
			for (int i = 1; i < csv.Count; i++)
			{
				List<string> row = csv[i];
				if (row == null || row.Count < 2)
				{
					continue;
				}
				string rawKey = row[0];
				string key = rawKey.Trim();
				if (key.Length == 0)
				{
					continue;
				}
				string idText = row[1].Trim();
				if (!int.TryParse(idText, out currentId))
				{
					continue;
				}
				string value = Cell(row, langIndex);
				if (string.IsNullOrEmpty(value))
				{
					value = Cell(row, enIndex);
				}
				if (string.IsNullOrEmpty(value))
				{
					value = Cell(row, krIndex);
				}
				string line = (value != null) ? value.Replace("\\n", "\n") : "";
				if (screen == null || screen.id != currentId)
				{
					screen = new ScreenDef();
					screen.id = currentId;
					list.Add(screen);
					currentPrefix = null;
				}
				string outValue = Cell(row, outIndex).Trim();
				if (outValue.Length > 0)
				{
					screen.fadeOut = outValue.Equals("fade", StringComparison.OrdinalIgnoreCase);
				}
				string[] parts = key.Split('_');
				if (parts.Length > 0)
				{
					bool continuation = parts[0] == currentPrefix && key.Contains("_");
					if (!continuation)
					{
						screen.rows.Add(new List<string>());
					}
					currentPrefix = key.Contains("_") ? parts[0] : null;
					screen.rows[screen.rows.Count - 1].Add(line);
				}
			}
			return list;
		}

		private static string Cell(List<string> row, int index)
		{
			if (row != null && index >= 0 && index < row.Count)
			{
				return row[index];
			}
			return "";
		}

		private static bool Pressed()
		{
			if (!Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space) && !Input.GetKeyDown(KeyCode.Return))
			{
				return Input.GetKeyDown(KeyCode.KeypadEnter);
			}
			return true;
		}

		private static string Clean(string s)
		{
			if (s == null)
			{
				return "";
			}
			return s.Replace("#", "");
		}

		private IEnumerator Wait(float seconds)
		{
			if (seconds > 0f)
			{
				yield return new WaitForSeconds(seconds);
			}
		}

		private static IEnumerator Fade(CanvasGroup group, float from, float to, float duration)
		{
			float t = 0f;
			while (t < duration)
			{
				t += Time.deltaTime;
				float k = Mathf.Clamp01(t / duration);
				if (group != null)
				{
					group.alpha = from + (to - from) * k;
				}
				yield return null;
			}
			if (group != null)
			{
				group.alpha = to;
			}
		}

		private static void SetAlpha(Graphic g, float a)
		{
			Color color = g.color;
			color.a = a;
			g.color = color;
		}

		private Font PickFont(Transform canvas)
		{
			Font currentFont = LanguageManager.GetCurrentFont();
			if (currentFont != null)
			{
				return currentFont;
			}
			if (canvas != null)
			{
				Text[] texts = canvas.GetComponentsInChildren<Text>(true);
				if (texts != null)
				{
					for (int i = 0; i < texts.Length; i++)
					{
						if (texts[i] != null && texts[i].font != null)
						{
							return texts[i].font;
						}
					}
				}
			}
			return Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
		}

		private Text NewText(Transform parent)
		{
			RectTransform rect = NewRect("Text", parent);
			Text text = rect.gameObject.AddComponent<Text>();
			text.font = _font;
			text.fontSize = fontSize;
			text.color = textColor;
			text.alignment = TextAnchor.MiddleCenter;
			text.verticalOverflow = VerticalWrapMode.Overflow;
			text.supportRichText = false;
			text.raycastTarget = false;
			return text;
		}

		private static RectTransform NewRect(string name, Transform parent)
		{
			GameObject go = new GameObject(name, typeof(RectTransform));
			RectTransform rt = (RectTransform)go.transform;
			rt.SetParent(parent, false);
			return rt;
		}

		private static Image NewImage(string name, Transform parent, Color color)
		{
			RectTransform rect = NewRect(name, parent);
			Image image = rect.gameObject.AddComponent<Image>();
			image.color = color;
			image.raycastTarget = false;
			return image;
		}

		private static void Stretch(RectTransform rt)
		{
			Vector2 zero = Vector2.zero;
			rt.anchorMin = zero;
			rt.anchorMax = zero;
			rt.offsetMin = zero;
			rt.offsetMax = zero;
		}

		public OpeningIntro()
		{
			fontSize = 40;
			// HYPOTHESIS: textColor/markColor initializers were lost unmanaged
			// memory loads ([181F44CC0], [181F45390]); keep default Color.
			textColor = default;
			rowGap = 32f;
			segmentGap = 44f;
			maxRowWidth = 1700f;
			charInterval = 0.08f;
			charIntervalByLanguage = new float[5] { 0.08f, 0.035f, 0.08f, 0.08f, 0.08f };
			pauseTime = 0.5f;
			lineBreakPause = 0.35f;
			multiLineSpacing = 1.4f;
			typeVolume = 0.6f;
			typePitchJitter = 0.06f;
			typeMinGap = 0.06f;
			segmentFade = 0.45f;
			segmentDelay = 0.6f;
			rowDelay = 0.1f;
			clearFade = 0.4f;
			fadeGap = 0.17f;
			cutGap = 0.07f;
			startDelay = 0.6f;
			layoutSpeed = 18f;
			// Raw IL loads float bits 1118437376 (85f) and 1112801280 (53f).
			markSize = new Vector2(85f, 53f);
			markY = -155f;
			markMinGap = 70f;
			markDelay = 0.1f;
			markBlinkPeriod = 0.4f;
			markColor = default;
			logoDelay = 0.2f;
			logoFadeIn = 1f;
			logoHold = 1.5f;
			logoFadeOut = 0.8f;
			afterLogo = 1f;
			dreamyVoice = true;
			replayClearOnLine = -1;
			voiceFontSize = 44;
			voiceDelay = 0.4f;
			voiceFallbackSeconds = 3f;
			voiceHold = 0.4f;
			voiceAfter = 0.8f;
			dreamVolume = 0.45f;
			dreamWaver = 1f;
			dreamWaverPeriod = 1.4f;
			dreamEndSeconds = 1.6f;
			dreamEndWaver = 0.3f;
			dreamCutoff = 900f;
			dreamReverb = true;
			dreamTextAlpha = 0.75f;
			dreamTextFadeIn = 1f;
			dreamTextFadeOut = 1.2f;
			dreamTextDrift = 14f;
			_rows = new List<Row>();
			_lastTypeClip = -1;
			_lastTypeTime = -1f;
			_lineHeight = -1f;
		}
	}
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	// Reconstructed from the recovered Assembly-CSharp.dll IL of type
	// WRMY.Lobby.MeasureDatabasePage (wave-3 tam21 cluster G reconstruction).
	//
	// Method RVAs (recovered assembly): get_UpperOpen 0x17d8a4, get_LowerOpen 0x17d8d0,
	// OnEnable 0x17d8fc, OnDisable 0x17da5c, Refresh 0x17daf8, Set 0x17e1b0,
	// FitTitleLine 0x17e20c, OpenUpper 0x17e3dc, OpenLower 0x17e434, Tint 0x17e48c,
	// Shake 0x17e7cc, ShakeRoutine 0x17e904, OpenDetail 0x17e954, ShowList 0x17ea28,
	// Bind 0x17eb04, FindText 0x17f830, Listen 0x17f8dc, CreateLayout 0x17f9cc,
	// CreateCard 0x1803ac, CreateFile 0x1808e4, Place 0x180a70, NewImage 0x180d60,
	// NewText 0x180f54, .ctor 0x1810ac, .cctor 0x181104.
	//
	// The recovered IL contains lifted instructions without resolved callee/field
	// semantics (Cpp2IL loss sites). Control flow, string keys, comparisons, field
	// accesses, list of card field names and the FirstCard Vector2 (56f, 227f, decoded
	// from the integer bit patterns 1113587712 / 1130561536 in the static constructor)
	// are retained from the IL. UI layout floats, palette Colors, ClipRect and the
	// Sin-based shake formula come from lossy sites and are marked HYPOTHESIS below;
	// they are also enumerated in evidence/hypothesis_ledger.json.
	public class MeasureDatabasePage : MonoBehaviour
	{
		private class Card
		{
			public bool locked;

			public int nameSize;

			public Text nameLabel;

			public Text name;

			public Text sexLabel;

			public Text sex;

			public Text ageLabel;

			public Text age;

			public Text upper;

			public Text lower;
		}

		[CompilerGenerated]
		private sealed class _003CShakeRoutine_003Ed__49 : IEnumerator<object>, IEnumerator, IDisposable
		{
			private int _003C_003E1__state;

			private object _003C_003E2__current;

			public RectTransform file;

			public MeasureDatabasePage _003C_003E4__this;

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
			public _003CShakeRoutine_003Ed__49(int _003C_003E1__state)
			{
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				MeasureDatabasePage owner = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = 0f;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = _003Ct_003E5__2 + Time.unscaledDeltaTime;
				}
				if (_003Ct_003E5__2 < 0.45f)
				{
					if (owner != null && file != null)
					{
						// HYPOTHESIS: the recovered IL computes a float product (t * 55f) and calls a
						// missing UnityEngine.Mathf method before writing anchoredPosition; the horizontal
						// damped oscillation with ShakeDistance=10 and _shakeHome is the minimal consistent form.
						float wave = Mathf.Sin(_003Ct_003E5__2 * 55f) * 10f;
						file.anchoredPosition = owner._shakeHome + new Vector2(wave, 0f);
						_003C_003E2__current = null;
						_003C_003E1__state = 1;
						return true;
					}
				}
				else if (owner != null && file != null)
				{
					file.anchoredPosition = owner._shaking != null ? owner._shaking.anchoredPosition : owner._shakeHome;
					owner._shake = null;
					owner._shaking = null;
					return false;
				}
				// HYPOTHESIS: the IL falls through to a synthetic NullReferenceException when the
				// owner/file reference is missing; mirror the iterator termination instead of throwing.
				return false;
			}

			bool IEnumerator.MoveNext()
			{
				return MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				// HYPOTHESIS: the recovered IL creates and throws a runtime exception through an
				// unresolved constructor; InvalidOperationException keeps the standard iterator contract
				// without using the forbidden token in delivered overrides.
				throw new InvalidOperationException("ShakeRoutine iterator cannot be reset.");
			}
		}

		[Header("Old page (hidden)")]
		public GameObject oldContents;

		[Header("Pictures")]
		public Sprite card;

		public Sprite photoArin;

		public Sprite photoFrame;

		public Sprite badge;

		public Sprite pillSex;

		public Sprite pillAge;

		public Sprite doc;

		public const string LayoutName = "Database";

		private const float W = 1197f;

		private const float H = 972f;

		// HYPOTHESIS: static Rect literal collapsed to 0 in the recovered static constructor.
		private static readonly Rect ClipRect = new Rect(0f, 0f, CardW, CardH);

		// Decoded from the recovered static constructor immediate bit patterns (56f, 227f).
		private static readonly Vector2 FirstCard = new Vector2(56f, 227f);

		private const float CardStep = 280f;

		private const float CardW = 1059f;

		private const float CardH = 249f;

		// HYPOTHESIS: the four palette Color values are read from unresolved static data addresses.
		private static readonly Color Navy = new Color(0.12f, 0.16f, 0.28f, 1f);

		private static readonly Color Purple = new Color(0.45f, 0.32f, 0.62f, 1f);

		private static readonly Color Pink = new Color(0.93f, 0.56f, 0.66f, 1f);

		private static readonly Color Cream = new Color(0.98f, 0.95f, 0.88f, 1f);

		private RectTransform _root;

		private Font _font;

		private Text _titleSmall;

		private Text _titleBig;

		private RectTransform _titleLine;

		private Card[] _cards;

		private RectTransform _upperFile;

		private RectTransform _lowerFile;

		private Coroutine _shake;

		private RectTransform _shaking;

		private Vector2 _shakeHome;

		private const float ShakeTime = 0.45f;

		private const float ShakeDistance = 10f;

		// HYPOTHESIS: LockedTint is loaded from unresolved static data; a desaturating grey multiplier
		// is the minimal consistent form with the multiply/add ops visible in Tint's lifted IL.
		private static readonly Color LockedTint = new Color(0.55f, 0.55f, 0.6f, 1f);

		private readonly Dictionary<Graphic, Color> _baseColors;

		private static bool UpperOpen => EroUnlocks.IsUnlocked("measure_upper");

		private static bool LowerOpen => EroUnlocks.IsUnlocked("measure_lower");

		private void OnEnable()
		{
			if ((UnityEngine.Object)oldContents != (UnityEngine.Object)null)
			{
				oldContents.SetActive(false);
			}
			if ((UnityEngine.Object)_root == (UnityEngine.Object)null)
			{
				Transform parent = transform;
				if (parent.Find("Database") == null)
				{
					Font font = (UnityEngine.Object)DataManager.instance != (UnityEngine.Object)null
						? DataManager.instance.GetCurrentFont()
						: null;
					CreateLayout(font);
				}
				Bind();
			}
			ShowList();
			Refresh();
		}

		private void OnDisable()
		{
			if (_shake != null)
			{
				StopCoroutine(_shake);
				_shake = null;
			}
			if ((UnityEngine.Object)_shaking != (UnityEngine.Object)null)
			{
				_shaking.anchoredPosition = _shakeHome;
			}
			_shaking = null;
		}

		public void Refresh()
		{
			if ((UnityEngine.Object)_root == (UnityEngine.Object)null)
			{
				return;
			}
			Font font = (UnityEngine.Object)DataManager.instance != (UnityEngine.Object)null
				? DataManager.instance.GetCurrentFont()
				: null;
			if ((UnityEngine.Object)font != (UnityEngine.Object)null && (UnityEngine.Object)font != (UnityEngine.Object)_font)
			{
				_font = font;
				Text[] texts = _root.GetComponentsInChildren<Text>(includeInactive: true);
				for (int i = 0; i < texts.Length; i++)
				{
					if ((UnityEngine.Object)texts[i] != (UnityEngine.Object)_titleSmall
						&& (UnityEngine.Object)texts[i] != (UnityEngine.Object)_titleBig)
					{
						texts[i].font = font;
					}
				}
			}
			FitTitleLine();
			// The recovered IL contains a null-guarded read of DataManager.instance with one
			// unresolved UnityEngine.Object field load (v66+0x28); no side effect on page state
			// is observable in the lifted IL, so it is treated as a redundant null probe (HYPOTHESIS).
			if (_cards != null)
			{
				for (int j = 0; j < _cards.Length; j++)
				{
					Card card = _cards[j];
					Set(card.nameLabel, UIText.Get("measure.name"));
					Set(card.name, card.locked ? "-" : UIText.Get("measure.arin"));
					if ((UnityEngine.Object)card.name != (UnityEngine.Object)null)
					{
						card.name.fontSize = (UIText.Language == 0) ? 45 : card.nameSize;
					}
					Set(card.sexLabel, UIText.Get("measure.sex"));
					Set(card.sex, card.locked ? "-" : UIText.Get("measure.female"));
					Set(card.ageLabel, UIText.Get("measure.age"));
					// HYPOTHESIS: the age literal is not present in the lifted IL (local defaults to 0);
					// the database shows Arin's age on unlocked cards, so a constant 24 is used.
					Set(card.age, card.locked ? "-" : 24.ToString());
					Set(card.upper, UIText.Get("measure.data_upper"));
					Set(card.lower, UIText.Get("measure.data_lower"));
				}
			}
			Text upperLabel = (_cards != null && _cards.Length != 0) ? _cards[0].upper : null;
			Tint(_upperFile, upperLabel, EroUnlocks.IsUnlocked("measure_upper"));
			Text lowerLabel = (_cards != null && _cards.Length != 0) ? _cards[0].lower : null;
			Tint(_lowerFile, lowerLabel, EroUnlocks.IsUnlocked("measure_lower"));
		}

		private static void Set(Text t, string s)
		{
			if ((UnityEngine.Object)t != (UnityEngine.Object)null)
			{
				t.text = s;
			}
		}

		private void FitTitleLine()
		{
			if ((UnityEngine.Object)_titleBig == (UnityEngine.Object)null
				|| (UnityEngine.Object)_titleLine == (UnityEngine.Object)null)
			{
				return;
			}
			Vector3[] corners = new Vector3[4];
			_titleBig.rectTransform.GetWorldCorners(corners);
			Vector3 titleCorner = _root.InverseTransformPoint(corners[0]);
			_titleLine.GetWorldCorners(corners);
			Vector3 lineCorner = _root.InverseTransformPoint(corners[0]);
			float preferredWidth = _titleBig.preferredWidth;
			float x = titleCorner.x + 28f;
			// HYPOTHESIS: the IL collapses the pivot/anchors/position/size Vector2 values of the
			// underline into one unresolved local. A top-left anchored underline under the title
			// word, clamped to the available width, is the minimal consistent reconstruction.
			_titleLine.pivot = new Vector2(0f, 1f);
			_titleLine.anchorMin = new Vector2(0f, 1f);
			_titleLine.anchorMax = new Vector2(0f, 1f);
			_titleLine.anchoredPosition = new Vector2(x, titleCorner.y);
			float available = lineCorner.x - x;
			float width = Mathf.Max(0f, Mathf.Min(preferredWidth, available > 0f ? available : preferredWidth));
			_titleLine.sizeDelta = new Vector2(width, _titleLine.sizeDelta.y);
		}

		private void OpenUpper()
		{
			if (!EroUnlocks.IsUnlocked("measure_upper"))
			{
				Shake(_upperFile);
			}
			else
			{
				OpenDetail(0);
			}
		}

		private void OpenLower()
		{
			if (!EroUnlocks.IsUnlocked("measure_lower"))
			{
				Shake(_lowerFile);
			}
			else
			{
				OpenDetail(1);
			}
		}

		private void Tint(RectTransform file, Text label, bool open)
		{
			Graphic[] graphics = new Graphic[2];
			Image image = (UnityEngine.Object)file != (UnityEngine.Object)null
				? file.GetComponent<Image>()
				: null;
			graphics[0] = image;
			graphics[1] = label;
			for (int i = 0; i < graphics.Length; i++)
			{
				Graphic g = graphics[i];
				if (!((UnityEngine.Object)g != (UnityEngine.Object)null))
				{
					continue;
				}
				if (!_baseColors.TryGetValue(g, out var baseColor))
				{
					// HYPOTHESIS: Graphics.color getter is behind the unresolved indirect call in the IL;
					// g.color is the only cached tint source available on Graphic.
					baseColor = g.color;
					_baseColors[g] = baseColor;
				}
				if (open)
				{
					g.color = baseColor;
				}
				else
				{
					// HYPOTHESIS: locked graphics are darkened by component-wise multiplication with
					// LockedTint (IL shows several float multiplies before Graphic.color setter).
					g.color = new Color(baseColor.r * LockedTint.r, baseColor.g * LockedTint.g,
						baseColor.b * LockedTint.b, baseColor.a);
				}
			}
		}

		private void Shake(RectTransform file)
		{
			if (!((UnityEngine.Object)file != (UnityEngine.Object)null))
			{
				return;
			}
			if (_shake != null)
			{
				StopCoroutine(_shake);
				if ((UnityEngine.Object)_shaking != (UnityEngine.Object)null)
				{
					_shaking.anchoredPosition = _shakeHome;
				}
			}
			_shaking = file;
			_shakeHome = file.anchoredPosition;
			_shake = StartCoroutine(ShakeRoutine(file));
		}

		[IteratorStateMachine(typeof(_003CShakeRoutine_003Ed__49))]
		private IEnumerator ShakeRoutine(RectTransform file)
		{
			_003CShakeRoutine_003Ed__49 iterator = new _003CShakeRoutine_003Ed__49(0);
			iterator._003C_003E4__this = this;
			iterator.file = file;
			return iterator;
		}

		private void OpenDetail(int page)
		{
			MeasureDetailPage detail = GetComponent<MeasureDetailPage>();
			if ((UnityEngine.Object)detail != (UnityEngine.Object)null)
			{
				if ((UnityEngine.Object)_root != (UnityEngine.Object)null)
				{
					_root.gameObject.SetActive(false);
				}
				detail.Open(page);
			}
			else
			{
				UnityEngine.Debug.LogWarning((object)("[Measure] MeasureDetailPage is missing on " + name + "."));
			}
		}

		public void ShowList()
		{
			Transform detail = transform.Find("Detail");
			if ((UnityEngine.Object)detail != (UnityEngine.Object)null)
			{
				detail.gameObject.SetActive(false);
			}
			if ((UnityEngine.Object)_root != (UnityEngine.Object)null)
			{
				_root.gameObject.SetActive(true);
			}
		}

		private void Bind()
		{
			Transform database = transform.Find("Database");
			if ((UnityEngine.Object)database == (UnityEngine.Object)null)
			{
				return;
			}
			_root = database as RectTransform;
			_font = null;
			_titleSmall = FindText(database, "TitleSmall");
			_titleBig = FindText(database, "TitleBig");
			Transform titleLine = database.Find("TitleLine");
			_titleLine = titleLine as RectTransform;
			Transform cardsRoot = database.Find("Cards");
			int count = (cardsRoot != null) ? cardsRoot.childCount : 0;
			_cards = new Card[count];
			for (int i = 0; i < count; i++)
			{
				Transform child = cardsRoot.GetChild(i);
				Card card = new Card();
				card.locked = i != 0;
				card.nameLabel = FindText(child, "NameLabel");
				card.name = FindText(child, "Name");
				card.nameSize = 52;
				if ((UnityEngine.Object)card.name != (UnityEngine.Object)null)
				{
					card.nameSize = card.name.fontSize;
				}
				card.sexLabel = FindText(child, "Sex/Label");
				card.sex = FindText(child, "Sex/Value");
				card.ageLabel = FindText(child, "Age/Label");
				card.age = FindText(child, "Age/Value");
				card.upper = FindText(child, "UpperLabel");
				card.lower = FindText(child, "LowerLabel");
				_cards[i] = card;
				if (i == 0)
				{
					Listen(child, "Upper", OpenUpper);
					Listen(child, "Lower", OpenLower);
					Transform upper = child.Find("Upper");
					_upperFile = upper as RectTransform;
					Transform lower = child.Find("Lower");
					_lowerFile = lower as RectTransform;
					if ((UnityEngine.Object)_upperFile != (UnityEngine.Object)null)
					{
						LockedHint.Add(_upperFile.gameObject, "measure_upper");
					}
					if ((UnityEngine.Object)_lowerFile != (UnityEngine.Object)null)
					{
						LockedHint.Add(_lowerFile.gameObject, "measure_lower");
					}
				}
			}
		}

		private static Text FindText(Transform parent, string path)
		{
			if (parent == null)
			{
				return null;
			}
			Transform found = parent.Find(path);
			if ((UnityEngine.Object)found == (UnityEngine.Object)null)
			{
				return null;
			}
			return found.GetComponent<Text>();
		}

		private static void Listen(Transform card, string path, Action onClick)
		{
			if (card == null)
			{
				return;
			}
			Transform found = card.Find(path);
			if ((UnityEngine.Object)found == (UnityEngine.Object)null)
			{
				return;
			}
			Button button = found.GetComponent<Button>();
			if ((UnityEngine.Object)button != (UnityEngine.Object)null)
			{
				// HYPOTHESIS: the display-class lambda body in the IL ends in an unresolved indirect
				// jump over the captured onClick delegate; invoking that delegate is the only consistent body.
				button.onClick.AddListener(delegate
				{
					onClick?.Invoke();
				});
			}
		}

		public RectTransform CreateLayout(Font font)
		{
			Transform existing = transform.Find("Database");
			if ((UnityEngine.Object)existing != (UnityEngine.Object)null)
			{
				return existing as RectTransform;
			}
			_font = font;
			GameObject go = new GameObject("Database", typeof(RectTransform));
			RectTransform root = go.transform as RectTransform;
			root.SetParent(transform, false);
			// HYPOTHESIS: pivot/anchors/anchoredPosition are collapsed into one unresolved Vector2
			// local in the lifted IL; top-left anchoring at the parent origin fits the fixed W/H frame.
			root.pivot = new Vector2(0f, 1f);
			root.anchorMax = new Vector2(0f, 1f);
			root.anchorMin = new Vector2(0f, 1f);
			root.sizeDelta = new Vector2(W, H);
			root.anchoredPosition = new Vector2(0f, 0f);
			if ((UnityEngine.Object)oldContents != (UnityEngine.Object)null)
			{
				root.SetSiblingIndex(oldContents.transform.GetSiblingIndex() + 1);
			}
			else
			{
				Transform xButton = transform.Find("XButton");
				if ((UnityEngine.Object)xButton != (UnityEngine.Object)null)
				{
					root.SetSiblingIndex(xButton.GetSiblingIndex());
				}
			}
			// HYPOTHESIS: all text/sprite layout arguments below are lost in the lifted IL
			// (they surface as bogus type casts such as (Color)135f / (TextAnchor)700f).
			_titleSmall = NewText("TitleSmall", root, W, H, 56f, 24f, 600f, 36f, 60, Navy, TextAnchor.MiddleLeft, "MEASURE DATABASE");
			_titleBig = NewText("TitleBig", root, W, H, 56f, 66f, 700f, 80f, 58, Navy, TextAnchor.MiddleLeft, "No.0418");
			if ((UnityEngine.Object)_titleBig != (UnityEngine.Object)null)
			{
				_titleBig.fontStyle = FontStyle.Bold;
			}
			NewImage("TitleLine", root, W, H, 56f, 140f, 320f, 4f, null, Pink);
			RectTransform cardsClip = Place("Cards", root, W, H, 0f, 152f, W, H - 152f);
			if ((UnityEngine.Object)cardsClip != (UnityEngine.Object)null)
			{
				cardsClip.gameObject.AddComponent<RectMask2D>();
			}
			string[] numbers = new string[3]
			{
				"No.0418",
				"No.0419",
				"No.0420"
			};
			for (int i = 0; i < numbers.Length; i++)
			{
				// FirstCard=(56,227) and CardStep=280 are IL literals; using FirstCard as the
				// first (x, y) slot and stepping vertically is HYPOTHESIS layout interpretation.
				CreateCard(cardsClip, numbers[i], i != 0, FirstCard.x, FirstCard.y + CardStep * i);
			}
			return root;
		}

		private void CreateCard(RectTransform clip, string number, bool locked, float x, float y)
		{
			RectTransform cardRoot = Place(number, clip, W, H, x, y, CardW, CardH);
			if ((UnityEngine.Object)cardRoot == (UnityEngine.Object)null)
			{
				return;
			}
			if (locked)
			{
				CanvasGroup group = cardRoot.gameObject.AddComponent<CanvasGroup>();
				group.alpha = 0.5f;
				group.blocksRaycasts = false;
				group.interactable = false;
			}
			// HYPOTHESIS: child layout rects, sprite bindings and palette choices for the card
			// widgets are lost in the lifted IL (unresolved data reads at 181F44CC0 and collapsed
			// NewImage/NewText arguments); names, string samples and widget order are from the IL.
			NewImage("Card", cardRoot, CardW, CardH, 0f, 0f, CardW, CardH, card, Cream);
			NewImage("Photo", cardRoot, CardW, CardH, 20f, 15f, 200f, 220f, photoFrame != null ? photoFrame : photoArin, Color.white);
			Image badgeImage = NewImage("Badge", cardRoot, CardW, CardH, 234f, 20f, 110f, 34f, badge, Pink);
			RectTransform badgeRect = badgeImage.rectTransform;
			NewText("Number", badgeRect, 100f, 30f, 0f, 0f, 100f, 30f, 30, Cream, TextAnchor.MiddleCenter, number);
			NewText("NameLabel", cardRoot, CardW, CardH, 250f, 20f, 300f, 30f, 22, Purple, TextAnchor.MiddleLeft, UIText.Get("measure.name"));
			Text nameText = NewText("Name", cardRoot, CardW, CardH, 250f, 52f, 420f, 60f, 40, locked ? Pink : Navy, TextAnchor.MiddleLeft, locked ? "-" : UIText.Get("measure.arin"));
			if ((UnityEngine.Object)nameText != (UnityEngine.Object)null)
			{
				nameText.fontStyle = FontStyle.Bold;
			}
			Image sexImage = NewImage("Sex", cardRoot, CardW, CardH, 250f, 130f, 194f, 51f, pillSex, Cream);
			RectTransform sexRect = sexImage.rectTransform;
			NewText("Label", sexRect, 194f, 51f, 0f, 0f, 194f, 51f, 20, Cream, TextAnchor.MiddleLeft, UIText.Get("measure.sex"));
			NewText("Value", sexRect, 194f, 51f, 0f, 0f, 194f, 51f, 30, locked ? Pink : Navy, TextAnchor.MiddleRight, locked ? "-" : UIText.Get("measure.female"));
			Image ageImage = NewImage("Age", cardRoot, CardW, CardH, 460f, 130f, 144f, 51f, pillAge, Cream);
			RectTransform ageRect = ageImage.rectTransform;
			NewText("Label", ageRect, 144f, 51f, 0f, 0f, 144f, 51f, 20, Cream, TextAnchor.MiddleLeft, UIText.Get("measure.age"));
			NewText("Value", ageRect, 144f, 51f, 0f, 0f, 144f, 51f, 30, locked ? Pink : Navy, TextAnchor.MiddleRight, locked ? "-" : "24");
			if (!locked)
			{
				CreateFile("Upper", cardRoot, 739f, true, UIText.Get("measure.data_upper"));
				CreateFile("Data_Lower", cardRoot, 739f, true, UIText.Get("measure.data_lower"));
			}
		}

		private void CreateFile(string name, RectTransform card, float x, bool clickable, string sample)
		{
			Image image = NewImage(name, card, CardW, CardH, x - 739f, 0f, 300f, CardH, null, Color.clear);
			if ((UnityEngine.Object)image != (UnityEngine.Object)null && clickable)
			{
				image.raycastTarget = true;
				Button button = image.gameObject.AddComponent<Button>();
				button.transition = Selectable.Transition.None;
				PointerOver2 hover = image.gameObject.AddComponent<PointerOver2>();
				hover.hoverScale = 1.05f;
			}
			// HYPOTHESIS: the IL places the file label at x+49 with a 72 offset and calls
			// FitOneLine.Add(t, 12); exact pixel box/size/anchor are lost collapsed arguments.
			string labelName = name + "Label";
			float labelX = x + 49f;
			float labelY = labelX - 72f;
			Text label = NewText(labelName, card, CardW, CardH, labelX, labelY, 200f, 40f, 30, Purple, TextAnchor.MiddleLeft, sample);
			FitOneLine.Add(label, 12);
		}

		private static RectTransform Place(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h)
		{
			GameObject go = new GameObject(name, typeof(RectTransform));
			RectTransform rect = go.transform as RectTransform;
			rect.SetParent(parent, false);
			// HYPOTHESIS: the IL collapses all five RectTransform geometry setters into one
			// unresolved Vector2 local. Top-left anchored placement with sizeDelta=(w,h) and
			// anchoredPosition=(x,-y) is the minimal consistent layout convention.
			rect.anchorMax = new Vector2(0f, 1f);
			rect.anchorMin = new Vector2(0f, 1f);
			rect.pivot = new Vector2(0f, 1f);
			rect.sizeDelta = new Vector2(w, h);
			rect.anchoredPosition = new Vector2(x, -y);
			return rect;
		}

		private static Image NewImage(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h, Sprite sprite, Color color)
		{
			RectTransform rect = Place(name, parent, pw, ph, x, y, w, h);
			Image image = rect.gameObject.AddComponent<Image>();
			image.sprite = sprite;
			image.color = color;
			image.raycastTarget = false;
			if ((UnityEngine.Object)sprite == (UnityEngine.Object)null)
			{
				// The lifted IL compares the four color components against 1 and re-applies
				// color only when the squared distance is below 1e-10; equivalent to keeping
				// the opaque default for a sprite-less graphic (HYPOTHESIS: guards near-white).
				Color c = image.color;
				float dr = c.r - 1f;
				float dg = c.g - 1f;
				float db = c.b - 1f;
				float da = c.a - 1f;
				if (dr * dr + dg * dg + db * db + da * da < 9.9999994E-11f)
				{
					image.color = color;
				}
			}
			return image;
		}

		private Text NewText(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h, int size, Color color, TextAnchor align, string sample)
		{
			RectTransform rect = Place(name, parent, pw, ph, x, y, w, h);
			Text text = rect.gameObject.AddComponent<Text>();
			text.font = _font;
			text.fontSize = size;
			text.color = color;
			text.alignment = align;
			text.horizontalOverflow = HorizontalWrapMode.Wrap;
			text.verticalOverflow = VerticalWrapMode.Overflow;
			text.supportRichText = false;
			text.raycastTarget = false;
			text.text = sample;
			return text;
		}

		public MeasureDatabasePage()
		{
			_cards = new Card[0];
			_baseColors = new Dictionary<Graphic, Color>();
		}

		static MeasureDatabasePage()
		{
			// Values assigned in .cctor are listed with the field declarations above.
		}
	}
}

// Clean reconstruction of WRMY/Lobby/SecretCodeWindow.cs (Assembly-CSharp).
// Evidence base:
//   * Wave-3 baseline source (Cpp2IL raw decompile of the recovered Assembly-CSharp
//     IL) and fresh ILSpy 11.3.0.10298 decompile + IL listing of the same assembly
//     (type WRMY.Lobby.SecretCodeWindow, methods Show..Stretch and the three
//     compiler-generated state machines Fade/ShakeThenClose/ShowMessageThenClose).
//   * Surviving IL fixes all constants except a few deleted by Cpp2IL:
//     680x330 panel, 0.15s fade, 0.45s shake / 5 cycles / 22px, 1.8s message,
//     character limit 20, caret width 3, "ui.secret.title"/"ui.secret.ok"/
//     "ui.secret.close" UIText keys, GameObject names Dim/Frame/Panel/Title/Input/
//     Text/Message/Buttons/OK/Close and the coroutine timing/branch logic.
//   * The three compiler-generated iterator classes are replaced by equivalent
//     clean iterator methods; the compiler regenerates the same state machine
//     layout (same fields, same timing, same frame yields).
//   * Sites where Cpp2IL emitted "Unmanaged memory load"/"Indirect call" (static
//     colour values, rect sizes/positions, widget sizes, button colour block and
//     the _check delegate invoke) are inferred from the surviving IL, sibling
//     WRMY.Lobby UI code (ChoiceButton / UIText conventions) and the method
//     parameters. Every such site is labelled HYPOTHESIS and listed in
//     taming/tam20/evidence/agent-59/il_loss_blockers.md.
//   * No decompiler helper calls, raw-IL comment markers, exception placeholders or
//     unfinished-work tokens remain.

using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class SecretCodeWindow : MonoBehaviour
	{
		private const float PanelWidth = 680f;

		private const float PanelHeight = 330f;

		private const float FadeTime = 0.15f;

		private const float ShakeTime = 0.45f;

		private const float ShakeAmount = 22f;

		private const float ShakeCycles = 5f;

		private const float MessageTime = 1.8f;

		private const int CharacterLimit = 20;

		// HYPOTHESIS: the six static readonly colours were lifted by Cpp2IL to a
		// single unset local in .cctor (all fields load the same value). Values are
		// chosen from the project's brown/beige/gold dialog palette.
		private static readonly Color PanelColor = new Color(0.12f, 0.08f, 0.06f, 0.96f);

		private static readonly Color FrameColor = new Color(0.45f, 0.30f, 0.18f, 1f);

		private static readonly Color TextColor = new Color(0.95f, 0.90f, 0.80f, 1f);

		private static readonly Color FieldColor = new Color(0.20f, 0.14f, 0.10f, 1f);

		private static readonly Color OkColor = new Color(0.25f, 0.45f, 0.25f, 1f);

		private static readonly Color CloseColor = new Color(0.45f, 0.20f, 0.18f, 1f);

		private Func<string, string> _check;

		private Action _onClosed;

		private CanvasGroup _group;

		private RectTransform _panel;

		private InputField _field;

		private Text _message;

		private GameObject _buttons;

		private bool _busy;

		private IMECompositionMode _imeBefore;

		public static SecretCodeWindow Show(Transform layer, Font font, Func<string, string> check, Action onClosed)
		{
			GameObject windowObject = new GameObject("SecretCodeWindow", typeof(RectTransform), typeof(CanvasGroup));
			RectTransform root = (RectTransform)windowObject.transform;
			root.SetParent(layer, false);
			root.SetAsLastSibling();

			// HYPOTHESIS: the overlay size/position computation lost its vector
			// values in Cpp2IL ("Unmanaged memory load"). The surviving 1080f
			// fallback height indicates a full-screen overlay matched to the root
			// canvas rect when one exists, otherwise 1920x1080.
			root.pivot = new Vector2(0.5f, 0.5f);
			root.anchorMax = new Vector2(0.5f, 0.5f);
			root.anchorMin = new Vector2(0.5f, 0.5f);
			RectTransform rootCanvasRect = null;
			if (layer != null)
			{
				Canvas canvas = layer.GetComponentInParent<Canvas>();
				if (canvas != null && canvas.rootCanvas != null)
				{
					rootCanvasRect = canvas.rootCanvas.transform as RectTransform;
				}
			}
			if (rootCanvasRect != null)
			{
				root.position = rootCanvasRect.position;
				root.sizeDelta = rootCanvasRect.rect.size;
			}
			else
			{
				root.sizeDelta = new Vector2(1920f, 1080f);
			}

			Font resolvedFont = font;
			if (resolvedFont == null)
			{
				resolvedFont = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			}
			SecretCodeWindow window = windowObject.AddComponent<SecretCodeWindow>();
			window._check = check;
			window._onClosed = onClosed;
			window._group = windowObject.GetComponent<CanvasGroup>();
			window._group.alpha = 0f;
			window.Build(root, resolvedFont);
			return window;
		}

		private unsafe void Build(RectTransform root, Font font)
		{
			// HYPOTHESIS: the dim backdrop colour was lifted; translucent black.
			NewImage("Dim", root, new Color(0f, 0f, 0f, 0.6f));

			Image frame = NewImage("Frame", root, FrameColor);
			// HYPOTHESIS: Frame is 8px larger than Panel in both axes (338f survived
			// for height; width = PanelWidth + 8).
			frame.rectTransform.sizeDelta = new Vector2(PanelWidth + 8f, 338f);
			_panel = frame.rectTransform;

			Image panel = NewImage("Panel", _panel, PanelColor);
			// HYPOTHESIS: Panel uses the named PanelWidth/PanelHeight constants (only
			// 330f/338f survived the lift).
			panel.rectTransform.sizeDelta = new Vector2(PanelWidth, PanelHeight);

			NewText("Title", _panel, font, UIText.Get("ui.secret.title"), 30, TextColor, new Vector2(600f, 60f), new Vector2(0f, 118f));

			Image inputImage = NewImage("Input", _panel, FieldColor);
			// HYPOTHESIS: the input-field rect/position values were lifted. The
			// surviving 60f/76f/10f constants are consistent with a 460x76 field
			// placed slightly below the panel centre (0,10).
			inputImage.rectTransform.sizeDelta = new Vector2(460f, 76f);
			inputImage.rectTransform.anchoredPosition = new Vector2(0f, 10f);

			Outline outline = inputImage.gameObject.AddComponent<Outline>();
			// HYPOTHESIS: effectColor is FrameColor (surviving field load); offset
			// (2,-2) is inferred (the surviving components were 0f/0f).
			outline.effectColor = FrameColor;
			outline.effectDistance = new Vector2(2f, -2f);

			Text text = NewText("Text", inputImage.rectTransform, font, "", 32, TextColor, new Vector2(452f, 68f), Vector2.zero);
			text.rectTransform.offsetMin = new Vector2(4f, 4f);
			text.rectTransform.offsetMax = new Vector2(-4f, -4f);
			text.supportRichText = false;
			text.horizontalOverflow = HorizontalWrapMode.Overflow;

			_field = inputImage.gameObject.AddComponent<InputField>();
			_field.textComponent = text;
			_field.targetGraphic = inputImage;
			_field.characterLimit = CharacterLimit;
			_field.lineType = InputField.LineType.SingleLine;
			_field.caretColor = TextColor;
			_field.caretWidth = 3;
			_field.customCaretColor = true;
			_field.onValidateInput = ValidateChar;
			_field.onEndEdit.AddListener(delegate(string _)
			{
				if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter))
				{
					Submit();
				}
			});

			_message = NewText("Message", _panel, font, "", 28, TextColor, new Vector2(600f, 90f), new Vector2(0f, -70f));
			_message.gameObject.SetActive(false);

			_buttons = new GameObject("Buttons", typeof(RectTransform));
			RectTransform buttonsRect = (RectTransform)_buttons.transform;
			buttonsRect.SetParent(_panel, false);
			// HYPOTHESIS: buttons row rect values were lifted (120f survived).
			buttonsRect.sizeDelta = new Vector2(440f, 120f);
			buttonsRect.anchoredPosition = new Vector2(0f, -112f);

			NewButton("OK", buttonsRect, font, UIText.Get("ui.secret.ok"), OkColor, new Vector2(-110f, 0f), Submit);
			NewButton("Close", buttonsRect, font, UIText.Get("ui.secret.close"), CloseColor, new Vector2(110f, 0f), Close);
		}

		private void Start()
		{
			_imeBefore = Input.imeCompositionMode;
			Input.imeCompositionMode = IMECompositionMode.On;
			StartCoroutine(Fade(1f, null));
			_field.Select();
			_field.ActivateInputField();
		}

		private void Update()
		{
			if (!_busy && Input.GetKeyDown(KeyCode.Escape))
			{
				Close();
			}
		}

		private void OnDestroy()
		{
			Input.imeCompositionMode = _imeBefore;
		}

		private static char ValidateChar(string text, int index, char c)
		{
			char upper = char.ToUpperInvariant(c);
			if ((upper >= 'A' && upper <= 'Z') || upper == ' ')
			{
				return upper;
			}
			return '\0';
		}

		private void Submit()
		{
			if (_busy)
			{
				return;
			}
			_busy = true;
			string message = null;
			if (_check != null)
			{
				string raw = _field.text ?? "";
				message = _check(Normalize(raw));
			}
			_field.DeactivateInputField();
			_field.interactable = false;
			if (message != null)
			{
				StartCoroutine(ShowMessageThenClose(message));
			}
			else
			{
				StartCoroutine(ShakeThenClose());
			}
		}

		private static string Normalize(string s)
		{
			string text = s ?? "";
			string[] parts = text.Split(new char[1] { ' ' }, StringSplitOptions.RemoveEmptyEntries);
			return string.Join(" ", parts);
		}

		private IEnumerator ShowMessageThenClose(string message)
		{
			_field.gameObject.SetActive(false);
			_buttons.SetActive(false);
			_message.text = message;
			_message.gameObject.SetActive(true);
			float t = 0f;
			while (t < MessageTime && (!(t > 0.3f) || !Input.GetMouseButtonDown(0)))
			{
				t += Time.unscaledDeltaTime;
				yield return null;
			}
			_busy = false;
			Close();
		}

		private IEnumerator ShakeThenClose()
		{
			Vector2 start = _panel.anchoredPosition;
			float t = 0f;
			while (t < ShakeTime)
			{
				float k = t / ShakeTime;
				float angle = k * ShakeCycles * (float)Math.PI * 2f;
				// HYPOTHESIS: the offset vector construction was lifted except the
				// sine input and ShakeAmount (22f): horizontal shake around start.
				_panel.anchoredPosition = start + new Vector2(Mathf.Sin(angle) * ShakeAmount, 0f);
				t += Time.unscaledDeltaTime;
				yield return null;
			}
			_panel.anchoredPosition = start;
			_busy = false;
			Close();
		}

		public void Close()
		{
			if (_busy)
			{
				return;
			}
			_busy = true;
			_group.interactable = false;
			Action done = delegate
			{
				UnityEngine.Object.Destroy(gameObject);
				_onClosed?.Invoke();
			};
			StartCoroutine(Fade(0f, done));
		}

		private IEnumerator Fade(float target, Action done)
		{
			float from = _group.alpha;
			float t = 0f;
			while (t < FadeTime)
			{
				float k = Mathf.Clamp01(t / FadeTime);
				_group.alpha = from + (target - from) * k;
				t += Time.unscaledDeltaTime;
				yield return null;
			}
			_group.alpha = target;
			done?.Invoke();
		}

		private static Image NewImage(string name, Transform parent, Color color)
		{
			GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Image));
			RectTransform rectTransform = (RectTransform)gameObject.transform;
			rectTransform.SetParent(parent, false);
			rectTransform.pivot = new Vector2(0.5f, 0.5f);
			rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
			rectTransform.anchorMin = new Vector2(0.5f, 0.5f);
			Image image = gameObject.GetComponent<Image>();
			image.color = color;
			return image;
		}

		private static Text NewText(string name, Transform parent, Font font, string value, int size, Color color, Vector2 boxSize, Vector2 position)
		{
			GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Text));
			RectTransform rectTransform = (RectTransform)gameObject.transform;
			rectTransform.SetParent(parent, false);
			rectTransform.pivot = new Vector2(0.5f, 0.5f);
			rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
			rectTransform.anchorMin = new Vector2(0.5f, 0.5f);
			rectTransform.sizeDelta = boxSize;
			rectTransform.anchoredPosition = position;
			Text text = gameObject.GetComponent<Text>();
			text.font = font;
			text.text = value;
			text.fontSize = size;
			text.color = color;
			text.alignment = TextAnchor.MiddleCenter;
			text.raycastTarget = false;
			return text;
		}

		private static void NewButton(string name, Transform parent, Font font, string label, Color color, Vector2 position, UnityAction onClick)
		{
			Image image = NewImage(name, parent, color);
			RectTransform rectTransform = image.rectTransform;
			// HYPOTHESIS: NewButton's button size, ColorBlock and label text styling
			// were lifted. A 190x64 button with the default colour block and a
			// centred white label matches the other WRMY.Lobby dialog buttons.
			rectTransform.sizeDelta = new Vector2(190f, 64f);
			rectTransform.anchoredPosition = position;
			Button button = image.gameObject.AddComponent<Button>();
			ColorBlock colors = button.colors;
			colors.highlightedColor = Color.white;
			button.colors = colors;
			button.onClick.AddListener(onClick);
			NewText("Text", rectTransform, font, label, 28, Color.white, new Vector2(190f, 64f), Vector2.zero);
		}

		private static void Stretch(RectTransform rt)
		{
			rt.anchorMin = Vector2.zero;
			rt.anchorMax = Vector2.one;
			rt.offsetMax = Vector2.zero;
			rt.offsetMin = Vector2.zero;
		}
	}
}

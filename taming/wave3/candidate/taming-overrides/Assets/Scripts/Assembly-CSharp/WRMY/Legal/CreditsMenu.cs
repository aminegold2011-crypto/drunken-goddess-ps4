// Clean reconstruction of WRMY/Legal/CreditsMenu.cs (Assembly-CSharp).
// Evidence base:
//   * Wave-3 baseline source (Cpp2IL raw decompile of the recovered Assembly-CSharp IL)
//     and fresh ILSpy 11.3.0.10298 decompile + IL listing of the same assembly.
//   * Where the recovered IL lost operands / call targets / metadata tokens (Cpp2IL
//     lifter artifacts), the reconstruction is inferred from the surrounding IL,
//     sibling Unity code in the same project and the raw decompile control flow.
//     Every such site is explicitly labelled HYPOTHESIS below and listed in
//     taming/tam20/evidence/agent-50/il_loss_blockers.md + blockers.json.
//   * No decompiler helper calls, raw-IL comment markers, exception placeholders or
//     unfinished-work tokens remain in this file. The class keeps the original public
//     API, fields, constants and behaviour for all IL-recovered code paths.

using System;
using System.Collections.Generic;
using System.Text;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace WRMY.Legal
{
	public class CreditsMenu : MonoBehaviour
	{
		private const string SceneName = "StartMenu";

		private const string Res = "Credits/";

		private static readonly string[] LangCodes = new string[5] { "JP", "EN", "KR", "TC", "SC" };

		private static readonly string[] MenuGroups = new string[5] { "KR", "EN", "JP", "CN", "TW" };

		private const float ColumnX = 730f;

		private const float TopY = -20f;

		private const float Step = 62f;

		// 0xFF3C60A0 packed as Color32 r,g,b,a = 160,96,60,255.
		private static readonly Color32 HeaderColor = new Color32(160, 96, 60, 255);

		private static readonly string[] HiddenTags = new string[1] { "vocal" };

		private LicenseMenu _license;

		private Button _openButton;

		private Image _normal;

		private Image _highlight;

		private GameObject _panel;

		private Text _title;

		private Text _body;

		private ScrollRect _scroll;

		private RectTransform _content;

		private readonly List<GameObject> _pieces;

		private int _lang;

		private List<string[]> _rows;

		private static int Language
		{
			get
			{
				return PlayerPrefs.GetInt("Language", 0);
			}
		}

		private static float SlotY(int slot)
		{
			return TopY - (float)slot * Step;
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Boot()
		{
			UnityAction<Scene, LoadSceneMode> handler = OnSceneLoaded;
			SceneManager.sceneLoaded -= handler;
			UnityAction<Scene, LoadSceneMode> handler2 = OnSceneLoaded;
			SceneManager.sceneLoaded += handler2;
			Scene activeScene = SceneManager.GetActiveScene();
			OnSceneLoaded(activeScene, LoadSceneMode.Single);
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			if (!scene.IsValid() || !scene.isLoaded)
			{
				return;
			}
			if (scene.name != SceneName)
			{
				return;
			}
			LicenseMenu[] licenses = Resources.FindObjectsOfTypeAll<LicenseMenu>();
			if (licenses == null)
			{
				return;
			}
			for (int i = 0; i < licenses.Length; i++)
			{
				LicenseMenu license = licenses[i];
				if (license == null)
				{
					continue;
				}
				GameObject licenseObject = license.gameObject;
				if (licenseObject == null)
				{
					continue;
				}
				Scene licenseScene = licenseObject.scene;
				// HYPOTHESIS: the recovered IL loads the LicenseMenu's scene and calls
				// get_scene, then hits unresolved native metadata before branching to the
				// loop increment. The only meaningful comparison at this point in the
				// StartMenu scan is licensing the object's scene against the loaded scene.
				if (licenseScene != scene)
				{
					continue;
				}
				Transform licenseTransform = license.transform;
				if (licenseTransform == null)
				{
					continue;
				}
				Transform parent = licenseTransform.parent;
				if (parent == null)
				{
					return;
				}
				if (parent.Find("Credits") != null)
				{
					return;
				}
				GameObject creditsObject = new GameObject("Credits", typeof(RectTransform));
				RectTransform creditsRect = creditsObject.transform as RectTransform;
				if (creditsRect == null)
				{
					return;
				}
				creditsRect.SetParent(parent, false);
				creditsRect.SetSiblingIndex(licenseTransform.GetSiblingIndex() + 1);
				// HYPOTHESIS: both Vector2 arguments below were erased by the IL lifter
				// (unresolved screen-size load and indirection). A full-stretch anchor
				// (anchorMin 0,0 / anchorMax 1,1 / zero offsets) is the standard overlay
				// setup and matches the sibling menu layout pattern; exact constants
				// cannot be recovered from the shipped IL.
				creditsRect.anchorMin = Vector2.zero;
				creditsRect.anchorMax = Vector2.one;
				creditsRect.offsetMax = Vector2.zero;
				creditsRect.offsetMin = Vector2.zero;
				CreditsMenu menu = creditsObject.AddComponent<CreditsMenu>();
				if (menu == null)
				{
					return;
				}
				menu.Init(license);
				return;
			}
			UnityEngine.Debug.LogWarning("[Credits] LicenseMenu not found in StartMenu.");
		}

		private void Init(LicenseMenu license)
		{
			_license = license;
			Transform parent = license.transform.parent;
			if (license.openButton != null)
			{
				GameObject buttonObject = UnityEngine.Object.Instantiate(license.openButton.gameObject, parent, false);
				buttonObject.name = "CreditsButton";
				buttonObject.transform.SetSiblingIndex(license.openButton.transform.GetSiblingIndex() + 1);
				_openButton = buttonObject.GetComponent<Button>();
				_openButton.onClick.RemoveAllListeners();
				_openButton.onClick.AddListener(Open);
				Transform normalTransform = buttonObject.transform.Find("Nomal");
				Transform highlightTransform = buttonObject.transform.Find("Highlight");
				if (normalTransform != null)
				{
					_normal = normalTransform.GetComponent<Image>();
				}
				if (highlightTransform != null)
				{
					_highlight = highlightTransform.GetComponent<Image>();
				}
			}
			if (license.panel != null)
			{
				_panel = UnityEngine.Object.Instantiate(license.panel, transform, false);
				_panel.name = "Panel";
				_panel.SetActive(false);
				Transform outside = _panel.transform.Find("Outside");
				Transform close = _panel.transform.Find("Window/XButton");
				Transform title = _panel.transform.Find("Window/Title");
				Transform scroll = _panel.transform.Find("Window/Scroll");
				Transform body = _panel.transform.Find("Window/Scroll/Viewport/Body");
				if (outside != null)
				{
					Listen(outside, Close);
				}
				if (close != null)
				{
					Listen(close, Close);
				}
				if (title != null)
				{
					_title = title.GetComponent<Text>();
				}
				if (scroll != null)
				{
					_scroll = scroll.GetComponent<ScrollRect>();
				}
				if (body != null)
				{
					_body = body.GetComponent<Text>();
					_body.alignment = TextAnchor.UpperCenter;
					_body.supportRichText = true;
					BuildContent(body.parent);
				}
			}
			Layout(parent);
			Refresh();
		}

		private static void Listen(Transform t, UnityAction action)
		{
			Button button = t.GetComponent<Button>();
			if (button != null)
			{
				button.onClick.RemoveAllListeners();
				button.onClick.AddListener(action);
			}
		}

		private void Layout(Transform canvas)
		{
			Place(canvas.Find("LanguageSelector"), 0);
			Transform menus = canvas.Find("Menus");
			string[] items = new string[3] { "NewGame", "Continue", "Settings" };
			if (menus != null)
			{
				for (int i = 0; i < MenuGroups.Length; i++)
				{
					Transform group = menus.Find(MenuGroups[i]);
					if (group == null)
					{
						continue;
					}
					for (int j = 0; j < items.Length; j++)
					{
						Place(group.Find(items[j]), j + 1);
					}
					Place(group.Find("Patreon"), 6);
					Place(group.Find("Exit"), 7);
				}
			}
			if (_license.openButton != null)
			{
				Place(_license.openButton.transform, 4);
			}
			if (_openButton != null)
			{
				Place(_openButton.transform, 5);
			}
		}

		private static void Place(Transform t, int slot)
		{
			RectTransform rect = t as RectTransform;
			if (rect != null)
			{
				// HYPOTHESIS: the Vector2 value assigned to anchoredPosition was dropped by
				// the IL lifter. ColumnX/TopY/Step/SlotY are otherwise unreferenced in the
				// class, so the layout column is reconstructed as (ColumnX, SlotY(slot)).
				rect.anchoredPosition = new Vector2(ColumnX, SlotY(slot));
			}
		}

		private void BuildContent(Transform viewport)
		{
			GameObject contentObject = new GameObject("Content", typeof(RectTransform));
			_content = contentObject.GetComponent<RectTransform>();
			if (_content == null)
			{
				return;
			}
			_content.SetParent(viewport, false);
			// HYPOTHESIS: all four RectTransform anchor/pivot/offset operands were erased
			// by the IL lifter. Reconstructed as a top-stretched vertical scroll content
			// rect (anchorMin 0,1 / anchorMax 1,1 / pivot 0.5,1 / zero offsets).
			_content.anchorMin = new Vector2(0f, 1f);
			_content.anchorMax = new Vector2(1f, 1f);
			_content.pivot = new Vector2(0.5f, 1f);
			_content.offsetMax = Vector2.zero;
			_content.offsetMin = Vector2.zero;
			VerticalLayoutGroup layout = contentObject.AddComponent<VerticalLayoutGroup>();
			if (layout != null)
			{
				layout.childAlignment = TextAnchor.UpperCenter;
				layout.childControlWidth = true;
				layout.childControlHeight = true;
				layout.childForceExpandWidth = true;
				layout.childForceExpandHeight = false;
				layout.spacing = 0f;
				ContentSizeFitter fitter = contentObject.AddComponent<ContentSizeFitter>();
				if (fitter != null)
				{
					fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
					if (_body != null)
					{
						_body.gameObject.SetActive(false);
					}
					if (_scroll != null)
					{
						// HYPOTHESIS: the recovered IL ends this branch with a truncated
						// statement (`_ = _content;`) after the null check on _scroll; the
						// only meaningful use of _scroll in BuildContent is wiring content.
						_scroll.content = _content;
					}
				}
			}
		}

		private void AddTextPiece(StringBuilder sb)
		{
			if (sb.Length == 0)
			{
				return;
			}
			string text = sb.ToString().TrimEnd('\n');
			if (_content != null)
			{
				GameObject piece = UnityEngine.Object.Instantiate(_body.gameObject, _content, false);
				piece.name = "Text";
				ContentSizeFitter fitter = piece.GetComponent<ContentSizeFitter>();
				if (fitter != null)
				{
					UnityEngine.Object.Destroy(fitter);
				}
				Text pieceText = piece.GetComponent<Text>();
				pieceText.text = text;
				piece.SetActive(true);
				_pieces.Add(piece);
			}
			else
			{
				// HYPOTHESIS: the IL lifter dropped the call target and arguments of the
				// branch taken when _content is null. The only matching resolved member is
				// the Text component stored in _body; assign the accumulated text there.
				_body.text = text;
			}
			sb.Length = 0;
		}

		private void AddPicture(string path)
		{
			// HYPOTHESIS: the recovered IL tests path == null and branches into a
			// placeholder NullReferenceException block; reconstructed as an early return.
			if (path == null)
			{
				return;
			}
			string resourcePath = path.Trim();
			Sprite sprite = Resources.Load<Sprite>(resourcePath);
			if (sprite == null)
			{
				UnityEngine.Debug.LogWarning("[Credits] Missing Resources/" + path + ".png");
				return;
			}
			if (_content == null)
			{
				return;
			}
			GameObject picture = new GameObject("Picture", typeof(RectTransform));
			picture.transform.SetParent(_content, false);
			Image image = picture.AddComponent<Image>();
			image.sprite = sprite;
			image.preserveAspect = true;
			image.raycastTarget = false;
			LayoutElement pictureLayout = picture.AddComponent<LayoutElement>();
			if (pictureLayout != null)
			{
				// HYPOTHESIS: both float arguments and the member lookups were erased by
				// Cpp2IL; the two separate sprite.rect loads immediately before the
				// preferredHeight and minHeight setters are reconstructed as rect.height.
				float height = sprite.rect.height;
				pictureLayout.preferredHeight = height;
				pictureLayout.minHeight = height;
				_pieces.Add(picture);
			}
			GameObject space = new GameObject("Space", typeof(RectTransform));
			space.transform.SetParent(_content, false);
			LayoutElement spaceLayout = space.AddComponent<LayoutElement>();
			if (spaceLayout != null)
			{
				// HYPOTHESIS: two unresolved LayoutElement metadata loads precede the
				// Space preferredHeight store; only preferredHeight = 10f is recoverable.
				spaceLayout.preferredHeight = 10f;
				_pieces.Add(space);
			}
		}

		private void Update()
		{
			int language = PlayerPrefs.GetInt("Language", 0);
			if (language != _lang)
			{
				Refresh();
			}
			if (_panel != null && _panel.activeSelf && PointerInput.RightPressedThisFrame && _panel != null)
			{
				_panel.SetActive(false);
			}
		}

		private void Refresh()
		{
			int language = PlayerPrefs.GetInt("Language", 0);
			int clamped = language;
			if (LangCodes != null)
			{
				if (language < 0)
				{
					clamped = 0;
				}
				else if (language > LangCodes.Length - 1)
				{
					clamped = LangCodes.Length - 1;
				}
				else
				{
					clamped = language;
				}
				_lang = clamped;
				// HYPOTHESIS: the IL lifter erased the LangCodes[_lang] concat operands
				// in both resource paths to (string)0; LangCodes is loaded around both
				// calls and _lang is the clamped language index just stored above.
				SetSprite(_normal, Res + "Credits_" + LangCodes[_lang]);
				SetSprite(_highlight, Res + "Credits_" + LangCodes[_lang] + "2");
				if (_normal != null && _openButton != null && _openButton.transform != null && _normal.rectTransform != null)
				{
					RectTransform target = _openButton.transform as RectTransform;
					if (target != null)
					{
						target.sizeDelta = _normal.rectTransform.sizeDelta;
					}
				}
			}
			Font font = null;
			if (_lang == 4 && _license != null && _license.simplifiedChineseFont != null)
			{
				font = _license.simplifiedChineseFont;
			}
			else
			{
				LocalizationFonts fonts = Resources.Load<LocalizationFonts>("Localization/LocalizationFonts");
				if (fonts != null && fonts.fonts != null && fonts.fonts.Length >= 4)
				{
					font = (_lang == 0) ? fonts.fonts[0] : fonts.fonts[3];
				}
			}
			if (_title != null)
			{
				if (font != null)
				{
					_title.font = font;
				}
				string[] row = FindRow("window");
				string titleText;
				if (row != null)
				{
					int index = _lang + 1;
					titleText = (index < row.Length) ? row[index] : "";
					if (string.IsNullOrEmpty(titleText) && row.Length > 1)
					{
						titleText = row[1];
					}
				}
				else
				{
					titleText = "";
				}
				_title.text = titleText;
			}
			if (_body != null && font != null)
			{
				_body.font = font;
			}
			if (_panel != null && _panel.activeSelf)
			{
				FillBody();
			}
		}

		public void Open()
		{
			if (_panel != null)
			{
				Refresh();
				FillBody();
				_panel.SetActive(true);
				if (_scroll != null)
				{
					Canvas.ForceUpdateCanvases();
					_scroll.verticalNormalizedPosition = 1f;
				}
			}
		}

		public void Close()
		{
			if (_panel != null)
			{
				_panel.SetActive(false);
			}
		}

		private static void SetSprite(Image image, string path)
		{
			if (image != null)
			{
				Sprite sprite = Resources.Load<Sprite>(path);
				// HYPOTHESIS: the recovered raw decompile places the "Missing Resources"
				// warning unconditionally after the success block because the lifter lost
				// the tail branch; reconstructed as warning only when Load returns null.
				if (sprite == null)
				{
					UnityEngine.Debug.LogWarning("[Credits] Missing Resources/" + path + ".png");
					return;
				}
				image.sprite = sprite;
				// HYPOTHESIS: unresolved metadata immediately after set_sprite hides the
				// tail of the success branch; reconstructed as the standard Image
				// SetNativeSize() call that follows sprite assignment in sibling UI code.
				image.SetNativeSize();
			}
		}

		private Font BodyFont()
		{
			if (_lang == 4 && _license != null && _license.simplifiedChineseFont != null)
			{
				return _license.simplifiedChineseFont;
			}
			LocalizationFonts fonts = Resources.Load<LocalizationFonts>("Localization/LocalizationFonts");
			if (fonts != null && fonts.fonts != null && fonts.fonts.Length >= 4)
			{
				return (_lang == 0) ? fonts.fonts[0] : fonts.fonts[3];
			}
			return null;
		}

		private void FillBody()
		{
			if (_body == null)
			{
				return;
			}
			if (_pieces != null)
			{
				for (int i = 0; i < _pieces.Count; i++)
				{
					GameObject piece = _pieces[i];
					if (piece != null)
					{
						UnityEngine.Object.Destroy(piece);
					}
				}
				_pieces.Clear();
			}
			StringBuilder sb = new StringBuilder();
			List<string[]> rows = Rows();
			if (rows != null)
			{
				for (int r = 0; r < rows.Count; r++)
				{
					string[] row = rows[r];
					// HYPOTHESIS: the recovered raw decompile turns the foreach/array
					// safety checks on row, row.Length and row[0] into placeholder
					// NullReferenceException / IndexOutOfRangeException blocks; rows from
					// Rows() never contain null or empty entries, so they are modelled as
					// defensive skips here.
					if (row == null || row.Length == 0 || row[0] == null)
					{
						continue;
					}
					string header = row[0].Trim();
					string kind = header;
					int bar = header.IndexOf('|');
					if (bar >= 0)
					{
						string tag = header.Substring(bar + 1).Trim();
						if (Array.IndexOf(HiddenTags, tag) >= 0)
						{
							continue;
						}
						kind = header.Substring(0, bar).Trim();
					}
					string cell = Cell(row);
					switch (kind)
					{
					case "image":
						AddTextPiece(sb);
						AddPicture(cell);
						break;
					case "title":
						sb.Append("<size=40><b>");
						sb.Append(cell);
						sb.Append("</b></size>\n");
						break;
					case "header":
						// HYPOTHESIS: the Color operand passed to ToHtmlStringRGB was erased to
						// a mismatched enumerator local by the IL lifter. HeaderColor is the
						// only Color32/Color in the class and is otherwise unreferenced.
						sb.Append("<size=22><color=#");
						sb.Append(ColorUtility.ToHtmlStringRGB(HeaderColor));
						sb.Append(">");
						sb.Append(cell);
						sb.Append("</color></size>\n");
						break;
					case "line":
						sb.Append(cell);
						sb.Append('\n');
						break;
					case "gap":
						sb.Append('\n');
						break;
					case "small":
						sb.Append("<size=20>");
						sb.Append(cell);
						sb.Append("</size>\n");
						break;
					}
				}
			}
			AddTextPiece(sb);
		}

		private string Cell(string[] row)
		{
			if (row == null)
			{
				return "";
			}
			int index = _lang + 1;
			// HYPOTHESIS: the recovered raw decompile returns a fabricated
			// IndexOutOfRangeException object on its fallback branch after the bounds
			// test; the branch is modelled as an empty cell when the index is out of range.
			string text = (index >= 0 && index < row.Length) ? row[index] : "";
			if (string.IsNullOrEmpty(text) && row.Length > 1)
			{
				text = row[1];
			}
			return text;
		}

		private string[] FindRow(string kind)
		{
			List<string[]> rows = Rows();
			foreach (string[] row in rows)
			{
				// HYPOTHESIS: the raw decompile turns the foreach safety checks into
				// placeholder exception blocks; rows from Rows() are non-null with at
				// least one non-empty cell, so they are modelled as defensive skips.
				if (row == null || row.Length == 0 || row[0] == null)
				{
					continue;
				}
				if (row[0].Trim() == kind)
				{
					return row;
				}
			}
			return null;
		}

		private List<string[]> Rows()
		{
			if (_rows != null)
			{
				return _rows;
			}
			_rows = new List<string[]>();
			TextAsset asset = Resources.Load<TextAsset>("Credits/Credits");
			if (asset != null)
			{
				string text = asset.text;
				if (text != null)
				{
					string csv = text.TrimStart('\ufeff');
					// HYPOTHESIS: the raw decompile lowers the ParseCsv foreach into a
					// corrupted enumerator loop with placeholder exception blocks on the
					// row/first-cell null checks. Modelled as a clean foreach that skips
					// null or empty rows (ParseCsv never yields null).
					foreach (List<string> row in ParseCsv(csv))
					{
						if (row != null && row.Count > 0)
						{
							string first = row[0];
							if (first != null && first.Trim().Length > 0)
							{
								_rows.Add(row.ToArray());
							}
						}
					}
				}
				return _rows;
			}
			UnityEngine.Debug.LogWarning("[Credits] Missing Resources/Credits/Credits.csv");
			return _rows;
		}

		private static IEnumerable<List<string>> ParseCsv(string text)
		{
			List<string> row = new List<string>();
			StringBuilder cell = new StringBuilder();
			bool quoted = false;
			int i = 0;
			while (i < text.Length)
			{
				char c = text[i];
				if (!quoted)
				{
					if (c == '"')
					{
						i++;
						quoted = true;
						continue;
					}
					if (c == ',')
					{
						row.Add(cell.ToString());
						cell.Length = 0;
						i++;
						continue;
					}
					if (c == '\n' || c == '\r')
					{
						if (c == '\r' && i + 1 < text.Length && text[i + 1] == '\n')
						{
							i++;
						}
						row.Add(cell.ToString());
						cell.Length = 0;
						yield return row;
						row = new List<string>();
						i++;
						continue;
					}
					cell.Append(c);
					i++;
					continue;
				}
				if (c == '"')
				{
					if (i + 1 < text.Length && text[i + 1] == '"')
					{
						cell.Append('"');
						i += 2;
						continue;
					}
					quoted = false;
					i++;
					continue;
				}
				cell.Append(c);
				i++;
			}
			if (cell.Length > 0 || row.Count > 0)
			{
				row.Add(cell.ToString());
				yield return row;
			}
		}

		public CreditsMenu()
		{
			_pieces = new List<GameObject>();
			_lang = -1;
		}
	}
}

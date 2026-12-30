using System;
using System.Collections.Generic;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class XwitterPage : MonoBehaviour
	{
		[Tooltip("Address bar text")]
		public Text urlText;

		[Tooltip("Area inside the window where the feed is laid out")]
		public RectTransform feedRoot;

		private const float ColumnWidth = 900f;

		private const float BannerHeight = 300f;

		private const float AvatarBig = 150f;

		private const float AvatarRing = 8f;

		private const float AvatarSmall = 64f;

		private const float Side = 24f;

		private const float PostTop = 18f;

		private const float PostBottom = 20f;

		private const float PostGap = 14f;

		private const float ImageMaxHeight = 520f;

		private const int JapaneseFont = 0;

		private static readonly Color Back;

		private static readonly Color Card;

		private static readonly Color Ink;

		private static readonly Color Sub;

		private static readonly Color Accent;

		private static Sprite _circle;

		private ScrollRect _scroll;

		private RectTransform _column;

		private Font _font;

		private Font _nameFont;

		private const float ActionIcon = 24f;

		private const float ActionSideWidth = 96f;

		private static readonly Dictionary<string, Sprite> _icons;

		public static string Url
		{
			get
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7064]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				if ("@Arin_LumielS2" != null)
				{
					string text = "@Arin_LumielS2".TrimStart('@');
					return "xwitter.com/" + text;
				}
				return (string)(object)new NullReferenceException();
			}
		}

		private void OnEnable()
		{
			if (urlText != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A7064]");
				if ((nint)0 == 0)
				{
					_ = 1;
				}
				string text = "@Arin_LumielS2".TrimStart('@');
				string text2 = "xwitter.com/" + text;
				urlText.text = text2;
			}
			PlayerData p;
			if (!(DataManager.instance != null))
			{
				p = null;
			}
			else
			{
				DataManager instance = DataManager.instance;
				p = instance.nowPlayer;
				if (instance.nowPlayer != null)
				{
					XwitterFeed.MarkRead(instance.nowPlayer);
				}
			}
			Build(p);
		}

		private void Build(PlayerData p)
		{
			//IL_020a: Expected I, but got Obj
			if (!(feedRoot != null))
			{
				return;
			}
			Font font = ((!(DataManager.instance != null)) ? null : DataManager.instance.GetCurrentFont());
			_font = font;
			if (_font == null)
			{
				Font builtinResource = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
				_font = builtinResource;
			}
			bool flag = DataManager.instance != null;
			bool flag2 = !flag;
			Font nameFont = null;
			if (!flag2)
			{
				Font font2 = DataManager.instance.GetFont(0);
				nameFont = font2;
			}
			_nameFont = nameFont;
			if (_nameFont == null)
			{
				_nameFont = _font;
			}
			if (_scroll == null)
			{
				CreateScroll();
			}
			bool flag3 = (nint)_column < 0;
			int childCount = _column.childCount;
			int num = childCount - 1;
			if (!flag3)
			{
				do
				{
					Transform child = _column.GetChild(num);
					child.SetParent(null, worldPositionStays: false);
					GameObject obj = child.gameObject;
					nint num2 = (nint)typeof(UnityEngine.Object);
					UnityEngine.Object.Destroy(obj);
					num--;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v656 @ rcx_v29 (Il2CppClass<UnityEngine.Object>)+E4]");
				}
				while ((nint)0 >= (nint)0);
			}
			BuildProfile(p);
			if (p != null)
			{
				List<XwitterPost> xwitterPosts = p.xwitterPosts;
				bool flag4 = (nint)p.xwitterPosts < 0;
				int num3 = xwitterPosts._size - 1;
				if (!flag4)
				{
					do
					{
						XwitterPost post = p.xwitterPosts[num3];
						BuildPost(post);
						num3--;
					}
					while ((nint)p.xwitterPosts >= 0);
				}
			}
			LayoutRebuilder.ForceRebuildLayoutImmediate(_column);
			_scroll.verticalNormalizedPosition = 1f;
		}

		private unsafe void CreateScroll()
		{
			//IL_005a: Expected VT, but got Ref
			//IL_0131: Expected VT, but got Ref
			//IL_0278: Expected VT, but got Ref
			//IL_02ca: Expected VT, but got Ref
			RectTransform rectTransform = NewRect("Scroll", feedRoot);
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804D2EA0");
			GameObject gameObject = rectTransform.gameObject;
			Image image = gameObject.AddComponent<Image>();
			Vector2 vector = default;
			image.color = (Color)(&vector);
			GameObject gameObject2 = rectTransform.gameObject;
			RectMask2D rectMask2D = gameObject2.AddComponent<RectMask2D>();
			RectTransform column = NewRect("Column", rectTransform);
			_column = column;
			Vector2 vector2 = default;
			_column.anchorMax = vector2;
			_column.anchorMin = vector2;
			_column.pivot = vector2;
			_column.anchoredPosition = vector2;
			_column.sizeDelta = vector2;
			GameObject gameObject3 = _column.gameObject;
			Image image2 = gameObject3.AddComponent<Image>();
			image2.color = (Color)(&vector);
			GameObject gameObject4 = _column.gameObject;
			VerticalLayoutGroup verticalLayoutGroup = gameObject4.AddComponent<VerticalLayoutGroup>();
			verticalLayoutGroup.spacing = 1f;
			verticalLayoutGroup.childControlHeight = true;
			verticalLayoutGroup.childControlWidth = true;
			verticalLayoutGroup.childForceExpandWidth = true;
			verticalLayoutGroup.childForceExpandHeight = false;
			GameObject gameObject5 = _column.gameObject;
			ContentSizeFitter contentSizeFitter = gameObject5.AddComponent<ContentSizeFitter>();
			contentSizeFitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
			RectTransform rectTransform2 = NewRect("Scrollbar", rectTransform);
			rectTransform2.anchorMin = vector2;
			rectTransform2.anchorMax = vector2;
			rectTransform2.pivot = vector2;
			rectTransform2.sizeDelta = vector2;
			rectTransform2.anchoredPosition = vector2;
			GameObject gameObject6 = rectTransform2.gameObject;
			Image image3 = gameObject6.AddComponent<Image>();
			image3.color = (Color)(&vector);
			RectTransform rectTransform3 = NewRect("Handle", rectTransform2);
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804D2EA0");
			GameObject gameObject7 = rectTransform3.gameObject;
			Image image4 = gameObject7.AddComponent<Image>();
			image4.color = (Color)(&vector);
			GameObject gameObject8 = rectTransform2.gameObject;
			Scrollbar scrollbar = gameObject8.AddComponent<Scrollbar>();
			scrollbar.direction = Scrollbar.Direction.BottomToTop;
			scrollbar.handleRect = rectTransform3;
			scrollbar.targetGraphic = image4;
			GameObject gameObject9 = rectTransform.gameObject;
			ScrollRect scroll = gameObject9.AddComponent<ScrollRect>();
			_scroll = scroll;
			_scroll.viewport = rectTransform;
			ScrollRect scroll2 = _scroll;
			scroll2.m_Content = _column;
			ScrollRect scroll3 = _scroll;
			scroll3.m_Horizontal = false;
			ScrollRect scroll4 = _scroll;
			scroll4.m_Vertical = true;
			ScrollRect scroll5 = _scroll;
			scroll5.m_MovementType = ScrollRect.MovementType.Clamped;
			ScrollRect scroll6 = _scroll;
			scroll6.m_ScrollSensitivity = 45f;
			_scroll.verticalScrollbar = scrollbar;
			_scroll.verticalScrollbarVisibility = ScrollRect.ScrollbarVisibility.AutoHide;
		}

		private unsafe void BuildProfile(PlayerData p)
		{
			//IL_0050: Expected VT, but got Ref
			//IL_05a2: Expected VT, but got Ref
			//IL_023a: Expected VT, but got Ref
			//IL_02c9: Expected VT, but got I4
			//IL_0303: Expected VT, but got I4
			//IL_03a1: Expected VT, but got I4
			//IL_04e1: Expected VT, but got I4
			//IL_055b: Expected I, but got Obj
			//IL_063c: Expected VT, but got I4
			RectTransform rectTransform = NewRect("Profile", _column);
			GameObject gameObject = rectTransform.gameObject;
			Image image = gameObject.AddComponent<Image>();
			Color color = default;
			image.color = (Color)(&color);
			GameObject gameObject2 = rectTransform.gameObject;
			VerticalLayoutGroup verticalLayoutGroup = gameObject2.AddComponent<VerticalLayoutGroup>();
			int num = default;
			RectOffset padding = new RectOffset(0, 0, 0, num);
			verticalLayoutGroup.padding = padding;
			verticalLayoutGroup.spacing = 4f;
			verticalLayoutGroup.childControlHeight = true;
			verticalLayoutGroup.childControlWidth = true;
			verticalLayoutGroup.childForceExpandWidth = true;
			verticalLayoutGroup.childForceExpandHeight = false;
			RectTransform rectTransform2 = NewRect("Banner", rectTransform);
			GameObject gameObject3 = rectTransform2.gameObject;
			Image image2 = gameObject3.AddComponent<Image>();
			Sprite sprite = Resources.Load<Sprite>("Xwitter/banner");
			image2.sprite = sprite;
			if (image2.sprite != null)
			{
			}
			image2.color = (Color)(&color);
			GameObject gameObject4 = rectTransform2.gameObject;
			LayoutElement layoutElement = gameObject4.AddComponent<LayoutElement>();
			layoutElement.minHeight = 300f;
			layoutElement.preferredHeight = 300f;
			RectTransform rectTransform3 = NewRect("AvatarRing", rectTransform2);
			Vector2 vector = default;
			rectTransform3.anchorMax = vector;
			rectTransform3.anchorMin = vector;
			rectTransform3.pivot = vector;
			rectTransform3.sizeDelta = vector;
			rectTransform3.anchoredPosition = vector;
			GameObject gameObject5 = rectTransform3.gameObject;
			Image image3 = gameObject5.AddComponent<Image>();
			Sprite sprite2 = Circle();
			image3.sprite = sprite2;
			image3.color = (Color)(&color);
			Avatar(rectTransform3, 150f);
			RectTransform rectTransform4 = NewRect("Space", rectTransform);
			GameObject gameObject6 = rectTransform4.gameObject;
			LayoutElement layoutElement2 = gameObject6.AddComponent<LayoutElement>();
			layoutElement2.minHeight = 81f;
			layoutElement2.preferredHeight = 81f;
			Font font = default;
			FontStyle style = default;
			Text text = NewText("Name", rectTransform, "アリン / ARIN @LU:MIÉL", 32, (Color)num, font, style);
			Indented(rectTransform, text);
			Text text2 = NewText("Handle", rectTransform, "@Arin_LumielS2", 22, (Color)num, font, style);
			Indented(rectTransform, text2);
			RectTransform rectTransform5 = NewRect("Space", rectTransform);
			GameObject gameObject7 = rectTransform5.gameObject;
			LayoutElement layoutElement3 = gameObject7.AddComponent<LayoutElement>();
			layoutElement3.minHeight = 8f;
			layoutElement3.preferredHeight = 8f;
			string value = UIText.Get("ui.xwitter.bio");
			Text text3 = NewText("Bio", rectTransform, value, 24, (Color)num, font, style);
			Indented(rectTransform, text3);
			RectTransform rectTransform6 = NewRect("Space", rectTransform);
			GameObject gameObject8 = rectTransform6.gameObject;
			LayoutElement layoutElement4 = gameObject8.AddComponent<LayoutElement>();
			layoutElement4.minHeight = 6f;
			layoutElement4.preferredHeight = 6f;
			string format = UIText.Get("ui.xwitter.following");
			string number = XwitterFeed.CountText(128);
			string arg = Bold(number);
			string text4 = string.Format(format, arg);
			string format2 = UIText.Get("ui.xwitter.followers");
			int followerCount = XwitterFeed.FollowerCount;
			string number2 = XwitterFeed.CountText(followerCount);
			string arg2 = Bold(number2);
			string text5 = string.Format(format2, arg2);
			string value2 = text4 + "\u3000\u3000" + text5;
			Text text6 = NewText("Follow", rectTransform, value2, 22, (Color)num, font, style);
			text6.supportRichText = true;
			Indented(rectTransform, text6);
			RectTransform rectTransform7 = NewRect("Space", rectTransform);
			GameObject gameObject9 = rectTransform7.gameObject;
			LayoutElement layoutElement5 = gameObject9.AddComponent<LayoutElement>();
			layoutElement5.minHeight = 4f;
			nint num2 = (nint)layoutElement5;
			layoutElement5.preferredHeight = 4f;
			if (p != null)
			{
			}
			string format3 = UIText.Get("ui.xwitter.posts");
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg3 = default;
			string value3 = string.Format(format3, arg3);
			Text text7 = NewText("Count", rectTransform, value3, 21, (Color)num, font, style);
			Indented(rectTransform, text7);
		}

		private unsafe void BuildPost(XwitterPost post)
		{
			//IL_004a: Expected I, but got Obj
			//IL_0057: Expected VT, but got Ref
			//IL_026a: Expected VT, but got I4
			//IL_0325: Expected VT, but got I4
			//IL_0376: Expected VT, but got I4
			RectTransform rectTransform = NewRect("Post", _column);
			GameObject gameObject = rectTransform.gameObject;
			Image image = gameObject.AddComponent<Image>();
			nint num = (nint)image;
			object obj = default;
			image.color = (Color)(&obj);
			GameObject gameObject2 = rectTransform.gameObject;
			VerticalLayoutGroup verticalLayoutGroup = gameObject2.AddComponent<VerticalLayoutGroup>();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			int left = default;
			int right = default;
			int top = default;
			int num2 = default;
			RectOffset padding = new RectOffset(left, right, top, num2);
			verticalLayoutGroup.padding = padding;
			verticalLayoutGroup.spacing = 6f;
			verticalLayoutGroup.childControlHeight = true;
			verticalLayoutGroup.childControlWidth = true;
			verticalLayoutGroup.childForceExpandWidth = true;
			verticalLayoutGroup.childForceExpandHeight = false;
			RectTransform rectTransform2 = NewRect("Avatar", rectTransform);
			GameObject gameObject3 = rectTransform2.gameObject;
			LayoutElement layoutElement = gameObject3.AddComponent<LayoutElement>();
			layoutElement.ignoreLayout = true;
			Vector2 vector = default;
			rectTransform2.anchorMax = vector;
			rectTransform2.anchorMin = vector;
			rectTransform2.pivot = vector;
			rectTransform2.sizeDelta = vector;
			rectTransform2.anchoredPosition = vector;
			Avatar(rectTransform2, 64f);
			RectTransform rectTransform3 = NewRect("Head", rectTransform);
			GameObject gameObject4 = rectTransform3.gameObject;
			HorizontalLayoutGroup horizontalLayoutGroup = gameObject4.AddComponent<HorizontalLayoutGroup>();
			horizontalLayoutGroup.spacing = 10f;
			horizontalLayoutGroup.childAlignment = TextAnchor.LowerLeft;
			horizontalLayoutGroup.childControlHeight = true;
			horizontalLayoutGroup.childControlWidth = true;
			horizontalLayoutGroup.childForceExpandHeight = false;
			horizontalLayoutGroup.childForceExpandWidth = false;
			Font font = default;
			FontStyle style = default;
			Text text = NewText("Name", rectTransform3, "アリン / ARIN @LU:MIÉL", 23, (Color)num2, font, style);
			text.horizontalOverflow = HorizontalWrapMode.Overflow;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A706F]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string format = UIText.Get("ui.date.month_day");
			int num3 = default;
			string text2 = num3.ToString();
			string key = "ui.month." + text2;
			string arg = UIText.Get(key);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			string text3 = string.Format(format, arg, arg2);
			string value = "@Arin_LumielS2 · " + text3;
			Text text4 = NewText("Meta", rectTransform3, value, 21, (Color)num2, font, style);
			text4.horizontalOverflow = HorizontalWrapMode.Overflow;
			string value2 = XwitterFeed.Text(post.id);
			Text text5 = NewText("Text", rectTransform, value2, 26, (Color)num2, font, style);
			text5.lineSpacing = 1.1f;
			Sprite sprite = XwitterFeed.Image(post.id);
			if (sprite != null)
			{
				Rect rect = sprite.rect;
				Rect rect2 = sprite.rect;
				bool flag = !(1f < rect2.width);
				float num4 = 1f;
				if (!flag)
				{
					num4 = rect2.width;
				}
				float num5 = rect.height * 774f;
				float num6 = num5 / num4;
				bool flag2 = !(520f > num6);
				float height = 520f;
				if (!flag2)
				{
					height = num6;
				}
				RectTransform rectTransform4 = NewRect("Image", rectTransform);
				GameObject gameObject5 = rectTransform4.gameObject;
				Image image2 = gameObject5.AddComponent<Image>();
				image2.sprite = sprite;
				image2.preserveAspect = true;
				image2.raycastTarget = false;
				Fixed(rectTransform4, height);
			}
			BuildActions(rectTransform, post);
		}

		private void BuildActions(RectTransform box, XwitterPost post)
		{
			PlayerData p;
			if (DataManager.instance != null)
			{
				DataManager instance = DataManager.instance;
				p = instance.nowPlayer;
			}
			else
			{
				p = null;
			}
			XwitterFeed.Reactions reactions = XwitterFeed.GetReactions(post, p);
			RectTransform rectTransform = NewRect("Space", box);
			GameObject gameObject = rectTransform.gameObject;
			LayoutElement layoutElement = gameObject.AddComponent<LayoutElement>();
			layoutElement.minHeight = 2f;
			layoutElement.preferredHeight = 2f;
			RectTransform rectTransform2 = NewRect("Actions", box);
			GameObject gameObject2 = rectTransform2.gameObject;
			HorizontalLayoutGroup horizontalLayoutGroup = gameObject2.AddComponent<HorizontalLayoutGroup>();
			horizontalLayoutGroup.childAlignment = TextAnchor.MiddleLeft;
			horizontalLayoutGroup.childControlHeight = true;
			horizontalLayoutGroup.childControlWidth = true;
			horizontalLayoutGroup.childForceExpandWidth = false;
			horizontalLayoutGroup.childForceExpandHeight = false;
			GameObject gameObject3 = rectTransform2.gameObject;
			LayoutElement layoutElement2 = gameObject3.AddComponent<LayoutElement>();
			layoutElement2.minHeight = 28f;
			layoutElement2.preferredHeight = 28f;
			Action(rectTransform2, "reply", reactions.replies);
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,4\"");
			Action(rectTransform2, "repost", reactions.replies);
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
			Action(rectTransform2, "like", reactions.replies);
			Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm7,0Ch\"");
			Action(rectTransform2, "views", reactions.replies);
			RectTransform rectTransform3 = NewRect("Side", rectTransform2);
			GameObject gameObject4 = rectTransform3.gameObject;
			HorizontalLayoutGroup horizontalLayoutGroup2 = gameObject4.AddComponent<HorizontalLayoutGroup>();
			horizontalLayoutGroup2.spacing = 22f;
			horizontalLayoutGroup2.childAlignment = TextAnchor.MiddleRight;
			horizontalLayoutGroup2.childControlHeight = true;
			horizontalLayoutGroup2.childControlWidth = true;
			horizontalLayoutGroup2.childForceExpandHeight = false;
			horizontalLayoutGroup2.childForceExpandWidth = false;
			GameObject gameObject5 = rectTransform3.gameObject;
			LayoutElement layoutElement3 = gameObject5.AddComponent<LayoutElement>();
			layoutElement3.minWidth = 96f;
			layoutElement3.preferredWidth = 96f;
			Icon(rectTransform3, "bookmark");
			Icon(rectTransform3, "share");
		}

		private void Action(RectTransform bar, string icon, int count)
		{
			RectTransform rectTransform = NewRect(icon, bar);
			GameObject gameObject = rectTransform.gameObject;
			HorizontalLayoutGroup horizontalLayoutGroup = gameObject.AddComponent<HorizontalLayoutGroup>();
			horizontalLayoutGroup.spacing = 6f;
			horizontalLayoutGroup.childAlignment = TextAnchor.MiddleLeft;
			horizontalLayoutGroup.childControlHeight = true;
			horizontalLayoutGroup.childControlWidth = true;
			horizontalLayoutGroup.childForceExpandHeight = false;
			horizontalLayoutGroup.childForceExpandWidth = false;
			GameObject gameObject2 = rectTransform.gameObject;
			LayoutElement layoutElement = gameObject2.AddComponent<LayoutElement>();
			layoutElement.flexibleWidth = 1f;
			Icon(rectTransform, icon);
			string value = XwitterFeed.CountText(count);
			Color color = default;
			Font font = default;
			FontStyle style = default;
			Text text = NewText("Count", rectTransform, value, 19, color, font, style);
			text.horizontalOverflow = HorizontalWrapMode.Overflow;
		}

		private unsafe static void Icon(RectTransform parent, string name)
		{
			//IL_006f: Expected VT, but got Ref
			//IL_00bc: Expected I, but got Obj
			//IL_00cc: Expected Obj, but got I
			//IL_00fe: Expected I, but got Obj
			//IL_010e: Expected Obj, but got I
			//IL_011e: Expected Obj, but got I
			object obj = default;
			while (true)
			{
				string text = name + "Icon";
				RectTransform rectTransform = NewRect(text, parent);
				GameObject gameObject = rectTransform.gameObject;
				Image image = gameObject.AddComponent<Image>();
				Sprite sprite = IconSprite(name);
				image.sprite = sprite;
				Color sub = Sub;
				image.color = (Color)(&obj);
				image.preserveAspect = true;
				image.raycastTarget = false;
				GameObject gameObject2 = rectTransform.gameObject;
				LayoutElement layoutElement = gameObject2.AddComponent<LayoutElement>();
				nint num = (nint)layoutElement;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v205 @ r8_v10 (Il2CppClass<UnityEngine.UI.LayoutElement>)+338]");
				object obj2 = 0;
				layoutElement.minWidth = 24f;
				layoutElement.preferredWidth = 24f;
				layoutElement.minHeight = 24f;
				nint num2 = (nint)layoutElement;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v223 @ r8_v16 (Il2CppClass<UnityEngine.UI.LayoutElement>)+398]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v223 @ r8_v16 (Il2CppClass<UnityEngine.UI.LayoutElement>)+3A0]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v169 @ rax_v24 (should have been resolved before IL gen)");
			}
		}

		private unsafe static Sprite IconSprite(string name)
		{
			//IL_0162: Expected VT, but got Ref
			if (_icons != null)
			{
				if (((Dictionary<object, object>)(object)_icons).TryGetValue((object)name, out object value) && (UnityEngine.Object)value != null)
				{
					return (Sprite)value;
				}
				string path = "Xwitter/Icons/" + name;
				Sprite sprite = Resources.Load<Sprite>(path);
				bool flag = sprite == null;
				bool flag2 = !flag;
				Sprite sprite2 = sprite;
				if (!flag2)
				{
					string path2 = "Xwitter/Icons/" + name;
					Texture2D texture2D = Resources.Load<Texture2D>(path2);
					bool flag3 = texture2D != null;
					bool flag4 = !flag3;
					sprite2 = sprite;
					if (!flag4)
					{
						if ((object)texture2D == null)
						{
							goto IL_018a;
						}
						int width = texture2D.width;
						int height = texture2D.height;
						object obj = default;
						Vector2 pivot = default;
						Sprite sprite3 = Sprite.Create(texture2D, (Rect)(&obj), pivot, 100f);
						sprite2 = sprite3;
					}
				}
				if (_icons != null)
				{
					((Dictionary<object, object>)(object)_icons)[(object)name] = sprite2;
					return sprite2;
				}
			}
			goto IL_018a;
			IL_018a:
			return (Sprite)(object)new NullReferenceException();
		}

		private unsafe static string Bold(string number)
		{
			//IL_0130: Expected VT, but got Ref
			string[] array = new string[5];
			if (array.Length > 0)
			{
				array[0] = "<b><color=#";
				object obj = default;
				string text = ColorUtility.ToHtmlStringRGB((Color)(&obj));
				if (array.Length > 1)
				{
					array[1] = text;
					if (array.Length > 2)
					{
						array[2] = ">";
						if (array.Length > 3)
						{
							array[3] = number;
							if (array.Length > 4)
							{
								array[4] = "</color></b>";
								return string.Concat(array);
							}
						}
					}
				}
			}
			return (string)(object)new IndexOutOfRangeException();
		}

		private static string DateText(int month, int day)
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [1829A706F]");
			if ((nint)0 == 0)
			{
				_ = 1;
			}
			string format = UIText.Get("ui.date.month_day");
			int num = default;
			string text = num.ToString();
			string key = "ui.month." + text;
			string arg = UIText.Get(key);
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_value_box\"");
			object arg2 = default;
			return string.Format(format, arg, arg2);
		}

		private unsafe void Avatar(RectTransform parent, float size)
		{
			//IL_010b: Expected I, but got Obj
			//IL_012b: Expected Obj, but got I
			//IL_0152: Expected I, but got Obj
			//IL_0162: Expected Obj, but got I
			//IL_0172: Expected Obj, but got I
			//IL_00e1: Expected VT, but got Ref
			RectTransform rectTransform = NewRect("Avatar", parent);
			Vector2 vector = default;
			rectTransform.pivot = vector;
			rectTransform.anchorMax = vector;
			rectTransform.anchorMin = vector;
			rectTransform.sizeDelta = vector;
			nint num = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v257 @ rax_v13 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num2 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v258 @ rcx_v12 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
			object obj = 0;
			rectTransform.anchoredPosition = vector;
			GameObject gameObject = rectTransform.gameObject;
			Image image = gameObject.AddComponent<Image>();
			Sprite sprite = Resources.Load<Sprite>("Xwitter/avatar");
			image.sprite = sprite;
			if (image.sprite == null)
			{
				Sprite sprite2 = Circle();
				image.sprite = sprite2;
				Vector2 accent = (Vector2)Accent;
				object obj2 = default;
				image.color = (Color)(&obj2);
			}
			nint num3 = (nint)image;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v320 @ r8_v11 (Il2CppClass<UnityEngine.UI.Image>)+2C8]");
			object obj3 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v320 @ r8_v11 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
			object obj4 = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Indirect jump: v181 @ rax_v22 (should have been resolved before IL gen)");
			/*Error: End of method reached without returning.*/;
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
			//IL_024d: Expected I, but got Obj
			//IL_0256: Expected Obj, but got I4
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v14 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v131 @ rdx_v14 (Il2CppClass<System.Type[]>)+40]");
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
					goto IL_027a;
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
							return (RectTransform)transform2;
						}
						goto IL_027a;
					}
				}
			}
			throw new NullReferenceException();
			IL_027a:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		private unsafe static Text NewText(string name, Transform parent, string value, int size, Color color, Font font, FontStyle style)
		{
			//IL_00cd: Expected VT, but got Ref
			RectTransform rectTransform = NewRect(name, parent);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if ((object)text != null)
					{
						Font font2 = default;
						text.font = font2;
						text.text = value;
						text.fontSize = size;
						FontStyle fontStyle = default;
						text.fontStyle = fontStyle;
						object obj = default;
						text.color = (Color)(&obj);
						text.alignment = TextAnchor.UpperLeft;
						text.horizontalOverflow = HorizontalWrapMode.Wrap;
						text.verticalOverflow = VerticalWrapMode.Overflow;
						text.supportRichText = false;
						text.raycastTarget = false;
						return text;
					}
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		private static void Indented(RectTransform box, Text text)
		{
			string text2 = text.name;
			string text3 = text2 + "Row";
			RectTransform rectTransform = NewRect(text3, box);
			GameObject gameObject = rectTransform.gameObject;
			VerticalLayoutGroup verticalLayoutGroup = gameObject.AddComponent<VerticalLayoutGroup>();
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803EDE40");
			int left = default;
			int right = default;
			int bottom = default;
			RectOffset padding = new RectOffset(left, right, 0, bottom);
			verticalLayoutGroup.padding = padding;
			verticalLayoutGroup.childControlHeight = true;
			verticalLayoutGroup.childControlWidth = true;
			verticalLayoutGroup.childForceExpandWidth = true;
			verticalLayoutGroup.childForceExpandHeight = false;
			Transform transform = text.transform;
			transform.SetParent(rectTransform, worldPositionStays: false);
		}

		private static void Fixed(RectTransform rt, float height)
		{
			// ILSpy could not decompile this member: Error decompiling @06000FAD WRMY.Lobby.XwitterPage.Fixed: Index was outside the bounds of the array.
			// Please report the exception below,
			// along with the assembly it came from, at https://github.com/icsharpcode/ILSpy/issues/new
			// Error decompiling @06000FAD WRMY.Lobby.XwitterPage.Fixed
			// in assembly "Assembly-CSharp"
			//  ---> System.IndexOutOfRangeException: Index was outside the bounds of the array.
			//    at Internal.Runtime.CompilerHelpers.ThrowHelpers.ThrowIndexOutOfRangeException() in offset 5
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadBlock(ImportedBlock block, CancellationToken cancellationToken) in ILReader.cs:line 523
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadInstructions(CancellationToken cancellationToken) in ILReader.cs:line 506
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadIL(MethodDefinitionHandle method, MethodBodyBlock body, GenericContext genericContext, ILFunctionKind kind, CancellationToken cancellationToken) in ILReader.cs:line 726
			//    at ICSharpCode.Decompiler.CSharp.CSharpDecompiler.DecompileBody(IMethod method, EntityDeclaration entityDecl, DecompileRun decompileRun, ITypeResolveContext decompilationContext, ExtensionInfo extensionInfo) in CSharpDecompiler.cs:line 2433
			// -- continuing with outer exception (ICSharpCode.Decompiler.DecompilerException) --
			// 
		}

		private static void Stretch(RectTransform rt)
		{
			Vector2 vector = default;
			rt.anchorMin = vector;
			rt.anchorMax = vector;
			rt.offsetMax = vector;
			rt.offsetMin = vector;
		}

		private unsafe static Sprite Circle()
		{
			//IL_008b: Expected Obj, but got I4
			//IL_0094: Expected Obj, but got I4
			//IL_00a2: Expected I, but got Obj
			//IL_02b2: Expected Obj, but got I4
			//IL_00ba: Expected F4, but got I4
			//IL_0146: Expected I, but got Obj
			//IL_0154: Unknown result type (might be due to invalid IL or missing references)
			//IL_0159: Expected Obj, but got Unknown
			//IL_018d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0192: Expected Obj, but got Unknown
			//IL_019b: Unknown result type (might be due to invalid IL or missing references)
			//IL_01a0: Expected Obj, but got Unknown
			//IL_01f6: Expected VT, but got Ref
			if (_circle == null)
			{
				bool mipChain = default;
				Texture2D texture2D = new Texture2D(128, 128, TextureFormat.RGBA32, mipChain);
				if ((object)texture2D != null)
				{
					texture2D.wrapMode = TextureWrapMode.Clamp;
					Color32[] array = new Color32[16384];
					object obj = 0;
					object obj2 = 0;
					nint num = (nint)typeof(Color32[]);
					object obj4 = default;
					Vector2 pivot = default;
					while (true)
					{
						float num2 = (float)obj2 - 63.5f;
						float num3 = num2 * num2;
						object obj3 = 0;
						nint num10;
						while (true)
						{
							float num4 = (float)obj3 - 63.5f;
							float num5 = num4 * num4;
							float num6 = num5 + num3;
							float num7;
							if (!(0f > num6))
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"sqrtss xmm0,xmm1\"");
								num7 = 0f;
							}
							else
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B36D8");
								num7 = num6;
							}
							float num8 = 63.5f - num7;
							float num9 = num8 + 0.5f;
							if (0f > num9 || num9 > 1f)
							{
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvttss2si eax,xmm1\"");
							if (array == null)
							{
								break;
							}
							num10 = (nint)(obj + obj3);
							obj3++;
							_ = 65535;
							bool flag = (nint)obj3 < 128;
							num = num10;
							if (flag)
							{
								continue;
							}
							goto IL_0184;
						}
						break;
						IL_0184:
						obj2++;
						obj -= -128;
						bool flag2 = (nint)obj < 16384;
						num = num10;
						if (!flag2)
						{
							texture2D.SetPixels32(array);
							texture2D.Apply();
							Sprite circle = Sprite.Create(texture2D, (Rect)(&obj4), pivot, 100f);
							_circle = circle;
							return _circle;
						}
					}
				}
				return (Sprite)(object)new NullReferenceException();
			}
			return _circle;
		}

		static XwitterPage()
		{
			//IL_0020: Expected VT, but got I
			Color color = default;
			Back = color;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
			Card = (Color)0;
			Ink = color;
			Sub = color;
			Accent = color;
			Dictionary<string, Sprite> icons = new Dictionary<string, Sprite>();
			_icons = icons;
		}
	}
}

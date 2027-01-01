using System;
using System.Collections.Generic;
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
				string text = "@Arin_LumielS2".TrimStart('@');
				return "xwitter.com/" + text;
			}
		}

		private void OnEnable()
		{
			if (urlText != null)
			{
				string text = "@Arin_LumielS2".TrimStart('@');
				urlText.text = "xwitter.com/" + text;
			}
			PlayerData p = null;
			if (DataManager.instance != null)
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
			if (!(feedRoot != null))
			{
				return;
			}
			Font font = ((!(DataManager.instance != null)) ? null : DataManager.instance.GetCurrentFont());
			_font = font;
			if (_font == null)
			{
				_font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
			}
			Font nameFont = null;
			if (DataManager.instance != null)
			{
				nameFont = DataManager.instance.GetFont(JapaneseFont);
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
			if (_column != null)
			{
				for (int i = _column.childCount - 1; i >= 0; i--)
				{
					Transform child = _column.GetChild(i);
					child.SetParent(null, worldPositionStays: false);
					UnityEngine.Object.Destroy(child.gameObject);
				}
			}
			BuildProfile(p);
			if (p != null)
			{
				List<XwitterPost> posts = p.xwitterPosts;
				if (posts != null)
				{
					for (int j = posts.Count - 1; j >= 0; j--)
					{
						BuildPost(posts[j]);
					}
				}
			}
			LayoutRebuilder.ForceRebuildLayoutImmediate(_column);
			_scroll.verticalNormalizedPosition = 1f;
		}

		private void CreateScroll()
		{
			RectTransform scrollRect = NewRect("Scroll", feedRoot);
			Stretch(scrollRect);
			GameObject scrollObject = scrollRect.gameObject;
			Image background = scrollObject.AddComponent<Image>();
			background.color = Back;
			scrollObject.AddComponent<RectMask2D>();
			RectTransform column = NewRect("Column", scrollRect);
			_column = column;
			_column.anchorMin = new Vector2(0f, 1f);
			_column.anchorMax = new Vector2(1f, 1f);
			_column.pivot = new Vector2(0.5f, 1f);
			_column.anchoredPosition = Vector2.zero;
			_column.sizeDelta = new Vector2(0f, 0f);
			Image columnImage = column.gameObject.AddComponent<Image>();
			columnImage.color = new Color(1f, 1f, 1f, 0f);
			VerticalLayoutGroup layout = column.gameObject.AddComponent<VerticalLayoutGroup>();
			layout.spacing = 1f;
			layout.childControlHeight = true;
			layout.childControlWidth = true;
			layout.childForceExpandWidth = true;
			layout.childForceExpandHeight = false;
			ContentSizeFitter fitter = column.gameObject.AddComponent<ContentSizeFitter>();
			fitter.verticalFit = ContentSizeFitter.FitMode.PreferredSize;
			RectTransform scrollbarRect = NewRect("Scrollbar", scrollRect);
			scrollbarRect.anchorMin = new Vector2(1f, 0f);
			scrollbarRect.anchorMax = new Vector2(1f, 1f);
			scrollbarRect.pivot = new Vector2(1f, 0.5f);
			scrollbarRect.sizeDelta = new Vector2(12f, 0f);
			scrollbarRect.anchoredPosition = Vector2.zero;
			Image scrollbarTrack = scrollbarRect.gameObject.AddComponent<Image>();
			scrollbarTrack.color = Card;
			RectTransform handleRect = NewRect("Handle", scrollbarRect);
			Image handleImage = handleRect.gameObject.AddComponent<Image>();
			handleImage.color = Sub;
			Scrollbar scrollbar = scrollbarRect.gameObject.AddComponent<Scrollbar>();
			scrollbar.direction = Scrollbar.Direction.BottomToTop;
			scrollbar.handleRect = handleRect;
			scrollbar.targetGraphic = handleImage;
			ScrollRect scroll = scrollRect.gameObject.AddComponent<ScrollRect>();
			_scroll = scroll;
			_scroll.viewport = scrollRect;
			_scroll.content = _column;
			_scroll.horizontal = false;
			_scroll.vertical = true;
			_scroll.movementType = ScrollRect.MovementType.Clamped;
			_scroll.scrollSensitivity = 45f;
			_scroll.verticalScrollbar = scrollbar;
			_scroll.verticalScrollbarVisibility = ScrollRect.ScrollbarVisibility.AutoHide;
		}

		private void BuildProfile(PlayerData p)
		{
			RectTransform profile = NewRect("Profile", _column);
			Image background = profile.gameObject.AddComponent<Image>();
			background.color = Card;
			VerticalLayoutGroup layout = profile.gameObject.AddComponent<VerticalLayoutGroup>();
			layout.padding = new RectOffset(0, 0, 0, 24);
			layout.spacing = 4f;
			layout.childControlHeight = true;
			layout.childControlWidth = true;
			layout.childForceExpandWidth = true;
			layout.childForceExpandHeight = false;
			RectTransform banner = NewRect("Banner", profile);
			Image bannerImage = banner.gameObject.AddComponent<Image>();
			Sprite bannerSprite = Resources.Load<Sprite>("Xwitter/banner");
			bannerImage.sprite = bannerSprite;
			if (bannerImage.sprite != null)
			{
				bannerImage.preserveAspect = true;
			}
			bannerImage.color = ((bannerSprite != null) ? Color.white : Card);
			LayoutElement bannerLayout = banner.gameObject.AddComponent<LayoutElement>();
			bannerLayout.minHeight = BannerHeight;
			bannerLayout.preferredHeight = BannerHeight;
			RectTransform ring = NewRect("AvatarRing", banner);
			ring.anchorMin = new Vector2(0f, 0f);
			ring.anchorMax = new Vector2(0f, 0f);
			ring.pivot = new Vector2(0.5f, 0.5f);
			ring.sizeDelta = new Vector2(AvatarBig + AvatarRing * 2f, AvatarBig + AvatarRing * 2f);
			ring.anchoredPosition = new Vector2(Side + AvatarBig * 0.5f + AvatarRing, AvatarBig * 0.5f);
			Image ringImage = ring.gameObject.AddComponent<Image>();
			ringImage.sprite = Circle();
			ringImage.color = Card;
			Avatar(ring, AvatarBig);
			RectTransform space1 = NewRect("Space", profile);
			LayoutElement spaceLayout1 = space1.gameObject.AddComponent<LayoutElement>();
			spaceLayout1.minHeight = 81f;
			spaceLayout1.preferredHeight = 81f;
			Text nameText = NewText("Name", profile, "アリン / ARIN @LU:MIÉL", 32, Ink, _nameFont, FontStyle.Bold);
			Indented(profile, nameText);
			Text handleText = NewText("Handle", profile, "@Arin_LumielS2", 22, Sub, _font, FontStyle.Normal);
			Indented(profile, handleText);
			RectTransform space2 = NewRect("Space", profile);
			LayoutElement spaceLayout2 = space2.gameObject.AddComponent<LayoutElement>();
			spaceLayout2.minHeight = 8f;
			spaceLayout2.preferredHeight = 8f;
			string bio = UIText.Get("ui.xwitter.bio");
			Text bioText = NewText("Bio", profile, bio, 24, Ink, _font, FontStyle.Normal);
			Indented(profile, bioText);
			RectTransform space3 = NewRect("Space", profile);
			LayoutElement spaceLayout3 = space3.gameObject.AddComponent<LayoutElement>();
			spaceLayout3.minHeight = 6f;
			spaceLayout3.preferredHeight = 6f;
			string followingFormat = UIText.Get("ui.xwitter.following");
			string followingNumber = XwitterFeed.CountText(128);
			string followingCount = Bold(followingNumber);
			string followingText = string.Format(followingFormat, followingCount);
			string followersFormat = UIText.Get("ui.xwitter.followers");
			int followerCount = XwitterFeed.FollowerCount;
			string followersNumber = XwitterFeed.CountText(followerCount);
			string followersCount = Bold(followersNumber);
			string followersText = string.Format(followersFormat, followersCount);
			string followLine = followingText + "\u3000\u3000" + followersText;
			Text followText = NewText("Follow", profile, followLine, 22, Sub, _font, FontStyle.Normal);
			followText.supportRichText = true;
			Indented(profile, followText);
			RectTransform space4 = NewRect("Space", profile);
			LayoutElement spaceLayout4 = space4.gameObject.AddComponent<LayoutElement>();
			spaceLayout4.minHeight = 4f;
			spaceLayout4.preferredHeight = 4f;
			int postCount = ((p != null && p.xwitterPosts != null) ? p.xwitterPosts.Count : 0);
			string postsFormat = UIText.Get("ui.xwitter.posts");
			string postsText = string.Format(postsFormat, postCount);
			Text countText = NewText("Count", profile, postsText, 21, Sub, _font, FontStyle.Normal);
			Indented(profile, countText);
		}

		private void BuildPost(XwitterPost post)
		{
			RectTransform postRect = NewRect("Post", _column);
			Image background = postRect.gameObject.AddComponent<Image>();
			background.color = Card;
			VerticalLayoutGroup layout = postRect.gameObject.AddComponent<VerticalLayoutGroup>();
			layout.padding = new RectOffset((int)Side, (int)Side, (int)PostTop, (int)PostBottom);
			layout.spacing = 6f;
			layout.childControlHeight = true;
			layout.childControlWidth = true;
			layout.childForceExpandWidth = true;
			layout.childForceExpandHeight = false;
			RectTransform avatarRoot = NewRect("Avatar", postRect);
			LayoutElement avatarLayout = avatarRoot.gameObject.AddComponent<LayoutElement>();
			avatarLayout.ignoreLayout = true;
			avatarRoot.anchorMin = new Vector2(0f, 1f);
			avatarRoot.anchorMax = new Vector2(0f, 1f);
			avatarRoot.pivot = new Vector2(0f, 1f);
			avatarRoot.sizeDelta = new Vector2(AvatarSmall, AvatarSmall);
			avatarRoot.anchoredPosition = new Vector2(Side, 0f - PostTop);
			Avatar(avatarRoot, AvatarSmall);
			RectTransform head = NewRect("Head", postRect);
			HorizontalLayoutGroup headLayout = head.gameObject.AddComponent<HorizontalLayoutGroup>();
			headLayout.spacing = 10f;
			headLayout.childAlignment = TextAnchor.LowerLeft;
			headLayout.childControlHeight = true;
			headLayout.childControlWidth = true;
			headLayout.childForceExpandHeight = false;
			headLayout.childForceExpandWidth = false;
			Text nameText = NewText("Name", head, "アリン / ARIN @LU:MIÉL", 23, Ink, _nameFont, FontStyle.Bold);
			nameText.horizontalOverflow = HorizontalWrapMode.Overflow;
			string date = DateText(post.month, post.day);
			string meta = "@Arin_LumielS2 · " + date;
			Text metaText = NewText("Meta", head, meta, 21, Sub, _font, FontStyle.Normal);
			metaText.horizontalOverflow = HorizontalWrapMode.Overflow;
			string body = XwitterFeed.Text(post.id);
			Text bodyText = NewText("Text", postRect, body, 26, Ink, _font, FontStyle.Normal);
			bodyText.lineSpacing = 1.1f;
			Sprite imageSprite = XwitterFeed.Image(post.id);
			if (imageSprite != null)
			{
				Rect rect = imageSprite.rect;
				Rect rect2 = imageSprite.rect;
				bool flag = !(1f < rect2.width);
				float num4 = 1f;
				if (!flag)
				{
					num4 = rect2.width;
				}
				float num5 = rect.height * 774f;
				float num6 = num5 / num4;
				bool flag2 = !(ImageMaxHeight > num6);
				float height = ImageMaxHeight;
				if (!flag2)
				{
					height = num6;
				}
				RectTransform imageRect = NewRect("Image", postRect);
				Image image = imageRect.gameObject.AddComponent<Image>();
				image.sprite = imageSprite;
				image.preserveAspect = true;
				image.raycastTarget = false;
				Fixed(imageRect, height);
			}
			BuildActions(postRect, post);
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
			RectTransform space = NewRect("Space", box);
			LayoutElement spaceLayout = space.gameObject.AddComponent<LayoutElement>();
			spaceLayout.minHeight = 2f;
			spaceLayout.preferredHeight = 2f;
			RectTransform actions = NewRect("Actions", box);
			HorizontalLayoutGroup actionsLayout = actions.gameObject.AddComponent<HorizontalLayoutGroup>();
			actionsLayout.childAlignment = TextAnchor.MiddleLeft;
			actionsLayout.childControlHeight = true;
			actionsLayout.childControlWidth = true;
			actionsLayout.childForceExpandWidth = false;
			actionsLayout.childForceExpandHeight = false;
			LayoutElement actionsElement = actions.gameObject.AddComponent<LayoutElement>();
			actionsElement.minHeight = 28f;
			actionsElement.preferredHeight = 28f;
			Action(actions, "reply", reactions.replies);
			Action(actions, "repost", reactions.reposts);
			Action(actions, "like", reactions.likes);
			Action(actions, "views", reactions.views);
			RectTransform side = NewRect("Side", actions);
			HorizontalLayoutGroup sideLayout = side.gameObject.AddComponent<HorizontalLayoutGroup>();
			sideLayout.spacing = 22f;
			sideLayout.childAlignment = TextAnchor.MiddleRight;
			sideLayout.childControlHeight = true;
			sideLayout.childControlWidth = true;
			sideLayout.childForceExpandHeight = false;
			sideLayout.childForceExpandWidth = false;
			LayoutElement sideElement = side.gameObject.AddComponent<LayoutElement>();
			sideElement.minWidth = ActionSideWidth;
			sideElement.preferredWidth = ActionSideWidth;
			Icon(side, "bookmark");
			Icon(side, "share");
		}

		private void Action(RectTransform bar, string icon, int count)
		{
			RectTransform rectTransform = NewRect(icon, bar);
			HorizontalLayoutGroup layout = rectTransform.gameObject.AddComponent<HorizontalLayoutGroup>();
			layout.spacing = 6f;
			layout.childAlignment = TextAnchor.MiddleLeft;
			layout.childControlHeight = true;
			layout.childControlWidth = true;
			layout.childForceExpandHeight = false;
			layout.childForceExpandWidth = false;
			LayoutElement element = rectTransform.gameObject.AddComponent<LayoutElement>();
			element.flexibleWidth = 1f;
			Icon(rectTransform, icon);
			string value = XwitterFeed.CountText(count);
			Text text = NewText("Count", rectTransform, value, 19, Sub, _font, FontStyle.Normal);
			text.horizontalOverflow = HorizontalWrapMode.Overflow;
		}

		private static void Icon(RectTransform parent, string name)
		{
			RectTransform rectTransform = NewRect(name + "Icon", parent);
			Image image = rectTransform.gameObject.AddComponent<Image>();
			image.sprite = IconSprite(name);
			image.color = Sub;
			image.preserveAspect = true;
			image.raycastTarget = false;
			LayoutElement element = rectTransform.gameObject.AddComponent<LayoutElement>();
			element.minWidth = ActionIcon;
			element.preferredWidth = ActionIcon;
			element.minHeight = ActionIcon;
			element.preferredHeight = ActionIcon;
			element.flexibleWidth = 0f;
			element.flexibleHeight = 0f;
		}

		private static Sprite IconSprite(string name)
		{
			if (_icons != null)
			{
				if (_icons.TryGetValue(name, out Sprite cached) && cached != null)
				{
					return cached;
				}
				string path = "Xwitter/Icons/" + name;
				Sprite sprite = Resources.Load<Sprite>(path);
				Sprite result = sprite;
				if (sprite == null)
				{
					string path2 = "Xwitter/Icons/" + name;
					Texture2D texture = Resources.Load<Texture2D>(path2);
					if (texture != null)
					{
						int width = texture.width;
						int height = texture.height;
						result = Sprite.Create(texture, new Rect(0f, 0f, width, height), new Vector2(0.5f, 0.5f), 100f);
					}
				}
				if (_icons != null)
				{
					_icons[name] = result;
					return result;
				}
				return result;
			}
			return null;
		}

		private static string Bold(string number)
		{
			string[] array = new string[5];
			array[0] = "<b><color=#";
			string text = ColorUtility.ToHtmlStringRGB(Accent);
			array[1] = text;
			array[2] = ">";
			array[3] = number;
			array[4] = "</color></b>";
			return string.Concat(array);
		}

		private static string DateText(int month, int day)
		{
			string format = UIText.Get("ui.date.month_day");
			string text = month.ToString();
			string key = "ui.month." + text;
			string arg = UIText.Get(key);
			return string.Format(format, arg, day);
		}

		private void Avatar(RectTransform parent, float size)
		{
			RectTransform rectTransform = NewRect("Avatar", parent);
			rectTransform.pivot = new Vector2(0.5f, 0.5f);
			rectTransform.anchorMax = new Vector2(0.5f, 0.5f);
			rectTransform.anchorMin = new Vector2(0.5f, 0.5f);
			rectTransform.sizeDelta = new Vector2(size, size);
			rectTransform.anchoredPosition = Vector2.zero;
			Image image = rectTransform.gameObject.AddComponent<Image>();
			image.sprite = Resources.Load<Sprite>("Xwitter/avatar");
			if (image.sprite == null)
			{
				image.sprite = Circle();
				image.color = Accent;
			}
		}

		private static RectTransform NewRect(string name, Transform parent)
		{
			GameObject gameObject = new GameObject(name, typeof(RectTransform));
			RectTransform rectTransform = gameObject.GetComponent<RectTransform>();
			if (rectTransform == null)
			{
				rectTransform = gameObject.AddComponent<RectTransform>();
			}
			rectTransform.SetParent(parent, worldPositionStays: false);
			return rectTransform;
		}

		private static Text NewText(string name, Transform parent, string value, int size, Color color, Font font, FontStyle style)
		{
			RectTransform rectTransform = NewRect(name, parent);
			if (rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if (gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if (text != null)
					{
						text.font = font;
						text.text = value;
						text.fontSize = size;
						text.fontStyle = style;
						text.color = color;
						text.alignment = TextAnchor.UpperLeft;
						text.horizontalOverflow = HorizontalWrapMode.Wrap;
						text.verticalOverflow = VerticalWrapMode.Overflow;
						text.supportRichText = false;
						text.raycastTarget = false;
						return text;
					}
				}
			}
			return null;
		}

		private static void Indented(RectTransform box, Text text)
		{
			string text2 = text.name;
			string text3 = text2 + "Row";
			RectTransform rectTransform = NewRect(text3, box);
			VerticalLayoutGroup layout = rectTransform.gameObject.AddComponent<VerticalLayoutGroup>();
			layout.padding = new RectOffset((int)Side, (int)Side, 0, 0);
			layout.childControlHeight = true;
			layout.childControlWidth = true;
			layout.childForceExpandWidth = true;
			layout.childForceExpandHeight = false;
			Transform transform = text.transform;
			transform.SetParent(rectTransform, worldPositionStays: false);
		}

		private static void Fixed(RectTransform rt, float height)
		{
			LayoutElement element = rt.gameObject.AddComponent<LayoutElement>();
			element.minHeight = height;
			element.preferredHeight = height;
			element.flexibleHeight = 0f;
		}

		private static void Stretch(RectTransform rt)
		{
			rt.anchorMin = Vector2.zero;
			rt.anchorMax = Vector2.one;
			rt.offsetMax = Vector2.zero;
			rt.offsetMin = Vector2.zero;
		}

		private static Sprite Circle()
		{
			if (_circle == null)
			{
				Texture2D texture = new Texture2D(128, 128, TextureFormat.RGBA32, mipChain: false);
				if (texture != null)
				{
					texture.wrapMode = TextureWrapMode.Clamp;
					Color32[] pixels = new Color32[16384];
					int index = 0;
					for (int y = 0; y < 128; y++)
					{
						float dy = (float)y - 63.5f;
						float dy2 = dy * dy;
						for (int x = 0; x < 128; x++)
						{
							float dx = (float)x - 63.5f;
							float dist2 = dx * dx + dy2;
							float dist = Mathf.Sqrt(dist2);
							float alpha = 63.5f - dist + 0.5f;
							byte a = (byte)(Mathf.Clamp01(alpha) * 255f);
							pixels[index] = new Color32(255, 255, 255, a);
							index++;
						}
					}
					texture.SetPixels32(pixels);
					texture.Apply();
					_circle = Sprite.Create(texture, new Rect(0f, 0f, 128f, 128f), new Vector2(0.5f, 0.5f), 100f);
					return _circle;
				}
				return null;
			}
			return _circle;
		}

		static XwitterPage()
		{
			Back = new Color(0.07f, 0.08f, 0.10f, 1f);
			Card = new Color(0.13f, 0.15f, 0.18f, 1f);
			Ink = new Color(0.95f, 0.96f, 0.97f, 1f);
			Sub = new Color(0.55f, 0.6f, 0.66f, 1f);
			Accent = new Color(0.16f, 0.62f, 0.96f, 1f);
			_icons = new Dictionary<string, Sprite>();
		}
	}
}

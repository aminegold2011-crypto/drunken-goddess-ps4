		public RectTransform CreateLayout(Font font)
		{
			Transform existing = base.transform.Find("Detail");
			if (existing != null)
			{
				return existing as RectTransform;
			}
			_font = font;
			if (circle == null)
			{
				circle = MakeSprite(Shape.Circle);
			}
			if (ring == null)
			{
				ring = MakeSprite(Shape.Ring);
			}
			if (triangle == null)
			{
				triangle = MakeSprite(Shape.Triangle);
			}
			GameObject rootObject = new GameObject("Detail", typeof(RectTransform));
			RectTransform root = rootObject.transform as RectTransform;
			root.SetParent(base.transform, false);
			// HYPOTHESIS: the lifted IL collapses the four root geometry setters onto one
			// unresolved Vector2 local; top-left pivot/anchors with the 1197x972 frame used
			// by every child call below matches the Database layout built the same way.
			root.pivot = new Vector2(0f, 1f);
			root.anchorMax = new Vector2(0f, 1f);
			root.anchorMin = new Vector2(0f, 1f);
			root.sizeDelta = new Vector2(W, H);
			Transform database = base.transform.Find("Database");
			Transform xButton = base.transform.Find("XButton");
			if (database != null)
			{
				root.SetSiblingIndex(database.GetSiblingIndex() + 1);
			}
			else if (xButton != null)
			{
				root.SetSiblingIndex(xButton.GetSiblingIndex());
			}
			// HYPOTHESIS: the lifted IL passes four unassigned floats and a bogus (Sprite)N
			// float where NewImage/NewText expect x, y, w, h and the sprite; names, root W/H,
			// the 510x765 popup frame (CreateMarker IL) and the serialized sprite field names
			// survive. Popups are centered in the 1197x972 root.
			Image popupUpperImage = NewImage("PopupUpper", root, W, H, 598.5f, 486f, 510f, 765f, popupUpper);
			Image popupLowerImage = NewImage("PopupLower", root, W, H, 598.5f, 486f, 510f, 765f, popupLower);
			popupLowerImage.gameObject.SetActive(false);
			for (int i = 0; i < PartIds.Length && i < DefaultSpots.Length; i++)
			{
				Image popup = ((i < 2) ? popupUpperImage : popupLowerImage);
				CreateMarker(popup.rectTransform, PartIds[i], DefaultSpots[i]);
			}
			// HYPOTHESIS: the four trailing float literals of each lifted NewText call are
			// recovered in argument order as x, y, width and font size; the height argument is
			// lost and is estimated from the font size. TextAnchor arguments are also lost, so
			// labels use MiddleLeft and the page counter (497..697, root center) MiddleCenter.
			Text fileName = NewText("FileName", root, W, H, 44f, 139f, 480f, 32f, 25, Navy, TextAnchor.MiddleLeft, "FileName");
			FitOneLine.Add(fileName, 11);
			NewImage("Photo", root, W, H, 598.5f, 486f, 510f, 765f, photoLarge);
			Image lineDiag = NewImage("LineDiag", root, W, H, 598.5f, 486f, 510f, 765f, null);
			lineDiag.color = Navy;
			Image lineFlat = NewImage("LineFlat", root, W, H, 598.5f, 486f, 510f, 765f, null);
			lineFlat.color = Navy;
			Image zoom = NewImage("Zoom", root, W, H, 296f, 378f, 510f, 765f, zoomBreastLeft);
			// HYPOTHESIS: Zoom's NewImage rect is lost except the spilling 296/378 literals,
			// and its following pivot/anchoredPosition setters consume unresolved Vector2
			// locals; (0.5,0.5) pivot with anchoredPosition (296,378) is inferred.
			zoom.rectTransform.pivot = new Vector2(0.5f, 0.5f);
			zoom.rectTransform.anchoredPosition = new Vector2(296f, 378f);
			Text dataLabel = NewText("DataLabel", root, W, H, 573f, 600f, 200f, 48f, 37, Pink, TextAnchor.MiddleLeft, "DataLabel");
			// IL sets fontStyle to (FontStyle)1 == FontStyle.Bold.
			dataLabel.fontStyle = FontStyle.Bold;
			NewText("PartName", root, W, H, 692f, 600f, 400f, 42f, 33, Navy, TextAnchor.MiddleLeft, "PartName");
			Image tableImage = NewImage("Table", root, W, H, 598.5f, 486f, 608f, 248f, table);
			RectTransform tableRect = tableImage.rectTransform;
			float[] colX = new float[3] { 21f, 217f, 381f };
			string[] headSamples = new string[3] { "Item", "First", "Now" };
			for (int i = 0; i < 3; i++)
			{
				NewText("Head" + i, tableRect, 608f, 248f, colX[i], 16f, 200f, 30f, 25, Navy, TextAnchor.MiddleLeft, headSamples[i]);
			}
			string[] rowSamples = new string[3] { "Size", "37mm", "37mm" };
			for (int r = 0; r < 4; r++)
			{
				float rowY = r * 40f + 74f;
				// HYPOTHESIS: Place() x/w/h for the row are lost; Col's lifted parent frame
				// (608x25) supplies the 25 height and full-width 608 rows centered at x=304.
				RectTransform row = Place("Row" + r, tableRect, 608f, 248f, 304f, rowY, 608f, 25f);
				for (int c = 0; c < 3; c++)
				{
					NewText("Col" + c, row, 608f, 25f, colX[c], 0f, 200f, 25f, 25, Navy, TextAnchor.MiddleLeft, rowSamples[c]);
				}
			}
			NewText("NameLabel", root, W, H, 859f, 445f, 300f, 40f, 30, Navy, TextAnchor.MiddleLeft, "NameLabel");
			Text nameText = NewText("Name", root, W, H, 604f, 461f, 500f, 76f, 60, Pink, TextAnchor.MiddleLeft, "Name");
			nameText.fontStyle = FontStyle.Bold;
			NewText("Age", root, W, H, 1059f, 482f, 100f, 40f, 30, Navy, TextAnchor.MiddleLeft, "Age");
			// HYPOTHESIS: PagePrev/PageNext use the generated triangle sprite; PagePrev is
			// rotated by Internal_FromEulerRad((0,0,PI)) == 180 degrees; button sizes 40x40,
			// PageNext y=482 and the BackButton ring sprite/Navy color are inferred (BackButton
			// color is an unresolved static data load [181F44DC0] in the lifted IL).
			Image pagePrev = NewImage("PagePrev", root, W, H, 462f, 482f, 40f, 40f, triangle);
			pagePrev.rectTransform.localRotation = Quaternion.Euler(0f, 0f, 180f);
			pagePrev.raycastTarget = true;
			pagePrev.color = Navy;
			Image pageNext = NewImage("PageNext", root, W, H, 712f, 482f, 40f, 40f, triangle);
			pageNext.raycastTarget = true;
			pageNext.color = Navy;
			Text pageText = NewText("PageText", root, W, H, 497f, 916f, 200f, 40f, 30, Navy, TextAnchor.MiddleCenter, "1 / 1");
			pageText.supportRichText = true;
			Image backButton = NewImage("BackButton", root, W, H, 62f, 18f, 40f, 40f, ring);
			backButton.color = Navy;
			backButton.raycastTarget = true;
			backButton.gameObject.SetActive(false);
			return root;
		}

		// Refresh reconstructs the detail panel from the recovered IL (RVA 0x182a1c,
		// code size 5236, 1395 lifted instructions). String keys, field accesses, control
		// flow, row table access and value formatting follow the IL; the few operands
		// that Cpp2IL dropped are marked HYPOTHESIS below and listed in the evidence
		// hypothesis ledger.
		private void Refresh()
		{
			// HYPOTHESIS: the leading DataManager.instance null checks read nowPlayer
			// (DataManager instance offset +0x28) into a local player and then call
			// GetCurrentFont(). The player is the object whose age (+0xA0) and
			// currentMonth/currentDay (+0x1C/+0x20) fields are read further down.
			PlayerData player = ((DataManager.instance != null) ? DataManager.instance.nowPlayer : null);
			Font font = ((DataManager.instance != null) ? DataManager.instance.GetCurrentFont() : null);
			if (font != null && font != _font)
			{
				_font = font;
				Text[] texts = _root.GetComponentsInChildren<Text>(true);
				for (int i = 0; i < texts.Length; i++)
				{
					if (texts[i].name != "NameLabel" && texts[i].name != "DataLabel" && texts[i].name != "PageText")
					{
						texts[i].font = font;
					}
				}
			}
			bool isUpper = _page == 0;
			if (_popupUpper != null)
			{
				_popupUpper.gameObject.SetActive(isUpper);
			}
			if (_popupLower != null)
			{
				_popupLower.gameObject.SetActive(!isUpper);
			}
			Set(_fileName, UIText.Get((_page != 0) ? "measure.file.lower" : "measure.file.upper"));
			Sprite sprite = ((_part == Part.BreastLeft) ? zoomBreastLeft : ((_part == Part.BreastRight) ? zoomBreastRight : ((_part == Part.Pussy) ? zoomPussy : zoomAnal)));
			if (_zoom != null)
			{
				_zoom.sprite = sprite;
				if (_analPulse != null)
				{
					if (_part == Part.Anal)
					{
						_analPulse.Use(AnalPulse.Shape.Anal);
					}
					else if (_part == Part.Pussy)
					{
						_analPulse.Use(AnalPulse.Shape.Pussy);
					}
					_analPulse.enabled = _part == Part.Anal || _part == Part.Pussy;
				}
				if (sprite != null)
				{
					// HYPOTHESIS: the Vector2 constructor and Rect field loads between
					// Sprite.get_rect and RectTransform.set_sizeDelta are dropped by the
					// lifted IL; the zoom image uses the sprite rect size.
					Rect rect = sprite.rect;
					_zoom.rectTransform.sizeDelta = new Vector2(rect.width, rect.height);
				}
			}
			Set(_name, UIText.Get("measure.arin"));
			// HYPOTHESIS: the age int is read from PlayerData.age (+0xA0) with a 0
			// fallback when player is null; Cpp2IL dropped the store into the spill slot
			// that the lifted IL then converts with Int32.ToString().
			int age = ((player != null) ? player.age : 0);
			Set(_age, "(" + age.ToString() + ")");
			Set(_partName, UIText.Get(PartKeys[(int)_part]));
			bool hasSnapshot = false;
			string dateText;
			if (_page == 0 && EroUnlocks.MeasureSnapshot(out int month, out int day, out float boobs, out float nipples))
			{
				hasSnapshot = true;
				dateText = string.Format(UIText.Get("ui.date.month_day"), UIText.Get("ui.month." + month.ToString()), day);
			}
			else
			{
				// HYPOTHESIS: without a snapshot (lower page or MeasureSnapshot failed)
				// the header date falls back to the current in-game date from
				// PlayerData.currentMonth/currentDay (+0x1C/+0x20), defaulting to
				// month 1 and day 1 when the player is null.
				int currentMonth = ((player != null) ? player.currentMonth : 1);
				int currentDay = ((player != null) ? player.currentDay : 1);
				dateText = string.Format(UIText.Get("ui.date.month_day"), UIText.Get("ui.month." + currentMonth.ToString()), currentDay);
			}
			Set(_head[0], UIText.Get("measure.table.item"));
			Set(_head[1], UIText.Get("measure.table.first"));
			// HYPOTHESIS: the lifted IL builds the " (" + "measure.table.now" + ")"
			// suffix only when hasSnapshot is false; the head[2] set_text operand itself
			// is dropped, so the combined string is inferred from the two constructed
			// locals.
			Set(_head[2], hasSnapshot ? dateText : (dateText + " (" + UIText.Get("measure.table.now") + ")"));
			string[] rowKeys = Rows(_part);
			for (int r = 0; r < 4; r++)
			{
				Set(_cells[r, 0], (r < rowKeys.Length) ? UIText.Get(rowKeys[r]) : "");
				if (r < rowKeys.Length)
				{
					float first = Value(_part, r, false, out string firstUnit);
					float now = Value(_part, r, true, out string nowUnit);
					Set(_cells[r, 1], WithSize(_part, r, first, Format(first) + firstUnit));
					string suffix = ((now > first + 0.0001f) ? (" (+" + Format(now - first) + ")") : "");
					Text nowCell = _cells[r, 2];
					Set(nowCell, WithSize(_part, r, now, Format(now) + nowUnit) + suffix);
					if (nowCell != null)
					{
						// HYPOTHESIS: the unresolved indirect call at Graphic slot +2A8 is
						// the Graphic.color setter (same slot as the cell color call); the
						// third column turns Pink when a delta suffix exists, Navy otherwise.
						nowCell.color = ((suffix.Length > 0) ? Pink : Navy);
					}
				}
				else
				{
					Set(_cells[r, 1], "");
					Set(_cells[r, 2], "");
				}
			}
			Set(_pageText, "PAGE  <color=#D62873>" + (_page + 1).ToString() + "</color> / " + Pages.Length.ToString());
			if (_pagePrev != null)
			{
				// HYPOTHESIS: the Pink/Navy selection for the prev/next arrows is dropped
				// from the lifted IL (the IsUnlocked result is computed and both branches
				// converge on one set_color call); Pink = open/active target, Navy = disabled.
				bool prevOpen = _page > 0 && PageOpen(_page - 1);
				_pagePrev.color = (prevOpen ? Pink : Navy);
			}
			if (_pageNext != null)
			{
				bool nextOpen = _page < Pages.Length - 1 && PageOpen(_page + 1);
				_pageNext.color = (nextOpen ? Pink : Navy);
			}
			FitColumns();
			PlaceLine();
			Animate();
		}

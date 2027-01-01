import re, pathlib, sys

P = pathlib.Path(__import__("os").environ.get("TAM08_DEMO_FILE", r"C:\taming\combined\DemoShowcase.cs"))
t = P.read_text(encoding="utf-8")

# 0) strip all //IL_ marker comment lines globally
lines = t.splitlines()
kept = [l for l in lines if not l.strip().startswith("//IL_")]
removed_il = len(lines) - len(kept)
t = "\n".join(kept) + "\n"

# 1) IEnumerator.Reset(): Note calls around NotSupportedException
pat_reset = re.compile(
    r'Cpp2ILHelpers\.NoteDecompilerIssue\("Method not found @18032C750"\);\s*\n\s*NotSupportedException ex = new NotSupportedException\(\);\s*\n\s*Cpp2ILHelpers\.NoteDecompilerIssue\("Method not found @18032C750"\);\s*\n\s*throw ex;')
t, n_reset = pat_reset.subn('throw new NotSupportedException();', t)

# 2) Slide.GetImages
old = '''		public unsafe List<Sprite> GetImages()
		{
			List<Sprite> list = new List<Sprite>();
			Sprite sprite = PickLanguage(images);
			if (sprite != null)
			{
				list.Add(sprite);
			}
			if (morePoses != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18101C140");
				List<object>.Enumerator enumerator = default;
				object obj = default;
				while (enumerator.MoveNext())
				{
					Sprite sprite3;
					if (obj != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v221 @ stack_-30+10]");
						Sprite sprite2 = PickLanguage((Sprite[])0);
						sprite3 = sprite2;
					}
					else
					{
						sprite3 = null;
					}
					if (sprite3 != null)
					{
						if (list == null)
						{
							throw new NullReferenceException();
						}
						list.Add(sprite3);
					}
				}
				((List<Shot>.Enumerator*)(&enumerator))->Dispose();
			}
			return list;
		}'''
new = '''		public List<Sprite> GetImages()
		{
			List<Sprite> list = new List<Sprite>();
			Sprite sprite = PickLanguage(images);
			if (sprite != null)
			{
				list.Add(sprite);
			}
			if (morePoses != null)
			{
				foreach (Shot morePose in morePoses)
				{
					if (morePose != null)
					{
						Sprite sprite2 = PickLanguage(morePose.images);
						if (sprite2 != null)
						{
							list.Add(sprite2);
						}
					}
				}
			}
			return list;
		}'''
assert old in t, "GetImages block not found"
t = t.replace(old, new)

# 3) Slide / Shot constructors
old = '''		public Slide()
		{
			Sprite[] array = new Sprite[5];
			images = array;
			List<Shot> list = new List<Shot>();
			morePoses = list;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}'''
new = '''		public Slide()
		{
			images = new Sprite[5];
			morePoses = new List<Shot>();
		}'''
assert old in t
t = t.replace(old, new)
old = '''		public Shot()
		{
			Sprite[] array = new Sprite[5];
			images = array;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
		}'''
new = '''		public Shot()
		{
			images = new Sprite[5];
		}'''
assert old in t
t = t.replace(old, new)

# 4) ButtonFx.Setup
old = '''		public void Setup(float scale, Graphic fillGraphic, Color normal, Color hover, Text text, Color textColorNormal, Color textColorHover)
		{
			hoverScale = scale;
			fill = fillGraphic;
			fillNormal = (Color)normal.r;
			Text text2 = default;
			label = text2;
			object obj = default;
			fillHover = (Color)obj;
			object obj2 = default;
			textNormal = (Color)obj2;
			object obj3 = default;
			textHover = (Color)obj3;
		}'''
new = '''		public void Setup(float scale, Graphic fillGraphic, Color normal, Color hover, Text text, Color textColorNormal, Color textColorHover)
		{
			hoverScale = scale;
			fill = fillGraphic;
			fillNormal = normal;
			label = text;
			fillHover = hover;
			textNormal = textColorNormal;
			textHover = textColorHover;
		}'''
assert old in t
t = t.replace(old, new)

# 5) ButtonFx.Update
start = t.index("\t\tprivate unsafe void Update()\n\t\t{\n\t\t\tfloat num = ((!hovering) ? 0f : 1f);")
end = t.index("\t\t}\n\t}\n\n\t[CompilerGenerated]\n\tprivate sealed class _003C_003Ec__DisplayClass64_0", start) + len("\t\t}\n")
old = t[start:end]
new = '''		private void Update()
		{
			float num = ((!hovering) ? 0f : 1f);
			float unscaledDeltaTime = Time.unscaledDeltaTime;
			float num2 = unscaledDeltaTime * 7f;
			float num3 = Mathf.Abs(num - k);
			if (num3 > num2)
			{
				k += Mathf.Sign(num - k) * num2;
			}
			else
			{
				k = num;
			}
			float num4 = k * k * (3f - 2f * k);
			num4 = Mathf.Clamp01(num4);
			float num5 = Mathf.Clamp01(Time.unscaledDeltaTime * 18f);
			float scale = ((!pressing) ? 1f : (1f - 0.04f * num5));
			base.transform.localScale = Vector3.one * (1f + (hoverScale - 1f) * num4) * scale;
			if (fill != null)
			{
				fill.color = Color.Lerp(fillNormal, fillHover, num4);
			}
			if (label != null)
			{
				label.color = Color.Lerp(textNormal, textHover, num4);
			}
		}
'''
t = t[:start] + new + t[end:]

# 6) PickLanguage
old_start = t.index("\tprivate static Sprite PickLanguage(Sprite[] images)\n\t{")
old_end = t.index("\n\tprivate void Awake()", old_start)
old = t[old_start:old_end]
new = '''	private static Sprite PickLanguage(Sprite[] images)
	{
		if (images != null && images.Length != 0)
		{
			int[] order = new int[3];
			order[0] = UIText.Language;
			order[1] = 2;
			order[2] = 1;
			for (int i = 0; i < order.Length; i++)
			{
				int index = order[i];
				if (index >= 0 && index < images.Length && images[index] != null)
				{
					return images[index];
				}
			}
			for (int j = 0; j < images.Length; j++)
			{
				if (images[j] != null)
				{
					return images[j];
				}
			}
		}
		return null;
	}
'''
t = t[:old_start] + new + t[old_end:]

# 7) Start(): smChoice - 1 == 0 -> isS
old = '''			object obj = playerData.smChoice - 1;
			bool isS = obj == null;'''
new = '''			bool isS = playerData.smChoice == 1;'''
assert old in t
t = t.replace(old, new)

P.write_text(t, encoding="utf-8")
print(f"removed_il={removed_il} reset_clean={n_reset} bytes={len(t)}")

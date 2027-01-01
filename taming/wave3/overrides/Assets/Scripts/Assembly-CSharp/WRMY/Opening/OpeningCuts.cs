using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Opening
{
	// Reconstructed from the shipped Assembly-CSharp.dll.
	// Public/serialized fields, their defaults, the layout table names/anchors and the
	// dialogue line triggers come from the binary IL. Several method bodies in the IL
	// lost their operands (Cpp2IL "Method not found"/unmanaged memory loads); every
	// formula or value reconstructed at such a site is marked HYPOTHESIS.
	public class OpeningCuts : MonoBehaviour
	{
		private class Heart
		{
			public RectTransform rect;

			public Vector2 home;

			public Vector2 dir;

			public float amp;

			public float period;

			public float phase;
		}

		private const string ArtDir = "OpeningCuts/";

		[Header("Line numbers (Arin_opening_opening.csv, 0-based)")]
		public int canLine = 5;

		public int classmatesLine = 9;

		public int schoolOffLine = 16;

		public int roomLine = 17;

		public int ytubeOffLine = 21;

		public int arinLine = 23;

		[Tooltip("Lines that darken the screen and lower the BGM, with the matching values below")]
		public int[] darkenLines = new int[4] { 30, 31, 32, 33 };

		public float[] darkenAlpha = new float[4] { 0.3f, 0.5f, 0.7f, 1f };

		public float[] bgmVolume = new float[4] { 0.7f, 0.5f, 0.3f, 0f };

		[Header("Timings")]
		public float popTime = 0.25f;

		public float popScale = 1.04f;

		public float offTime = 0.25f;

		public float offInterval = 0.3f;

		public float darkenTime = 1f;

		public Color background;

		[Header("Can")]
		public float canDelay = 0.15f;

		public float canFall = 0.28f;

		public float canBounce = 0.4f;

		public float shakeTime = 0.25f;

		public float shakeAmount = 8f;

		public Vector2 canStart = new Vector2(77f, 70f);

		public Vector2 canImpact = new Vector2(62f, -20f);

		public float canArcHeight = 40f;

		[Header("Hearts")]
		public float heartStagger = 0.05f;

		public Vector2 heartAmplitude = new Vector2(8f, 16f);

		public Vector2 heartPeriod = new Vector2(1.6f, 2.6f);

		public float heartTilt = 6f;

		public float heartPulse = 0.05f;

		private readonly Dictionary<string, Image> _img = new Dictionary<string, Image>();

		private readonly Dictionary<UnityEngine.Object, Coroutine> _tweens = new Dictionary<UnityEngine.Object, Coroutine>();

		private readonly List<Heart> _hearts = new List<Heart>();

		private RectTransform _root;

		private Image _black;

		private SoundManager _sound;

		private bool _heartsOn;

		private readonly Dictionary<string, Rect> _layout = new Dictionary<string, Rect>();

		// name, centre x, centre y, width, height.
		// HYPOTHESIS: the width/height components of every tuple are lost in the binary IL
		// (loaded from unresolved stack slots); names and centre coordinates are recovered.
		private static readonly (string name, float x, float y, float w, float h)[] CutLayout = new (string, float, float, float, float)[21]
		{
			("Cut01_Panel", 47f, -153.5f, 0f, 0f),
			("Cut01_Trail", 15.2f, -25.2f, 0f, 0f),
			("Cut01_Can", -93.8f, -31f, 0f, 0f),
			("Cut02", 0f, 0f, 0f, 0f),
			("Cut03", -559.2f, -4f, 0f, 0f),
			("Cut1", 0f, 0f, 0f, 0f),
			("Room", -47.2f, -14.8f, 0f, 0f),
			("Room_Ytube", -104.2f, 80f, 0f, 0f),
			("Room_Fap", 0f, 0f, 0f, 0f),
			("Arin", 12.8f, 22.8f, 0f, 0f),
			("Heart_00", -246.8f, 268f, 0f, 0f),
			("Heart_01", 338.2f, 215f, 0f, 0f),
			("Heart_02", -372f, 157f, 0f, 0f),
			("Heart_03", 458.5f, 153.2f, 0f, 0f),
			("Heart_04", 418f, 98f, 0f, 0f),
			("Heart_05", -375.2f, 5.5f, 0f, 0f),
			("Heart_06", -421.8f, -25.2f, 0f, 0f),
			("Heart_07", -411.5f, -75.5f, 0f, 0f),
			("Heart_08", 384.8f, -136f, 0f, 0f),
			("Heart_09", 426.2f, -191f, 0f, 0f),
			("Heart_10", -261.8f, -260f, 0f, 0f)
		};

		public void Build(Transform canvas, SoundManager sound)
		{
			_sound = sound;
			Transform content = Letterbox16x9.ContentRoot(canvas);
			string[] legacyCuts = new string[3] { "cut_1", "cut_2", "cut_3" };
			foreach (string legacy in legacyCuts)
			{
				Transform found = content != null ? content.Find(legacy) : null;
				if (found != null)
				{
					found.gameObject.SetActive(false);
				}
			}
			_root = NewRect("OpeningCuts", content);
			if (_root == null)
			{
				return;
			}
			Stretch(_root);
			int siblingIndex = 0;
			Transform gray = content != null ? content.Find("Gray") : null;
			if (gray != null)
			{
				siblingIndex = gray.GetSiblingIndex() + 1;
			}
			_root.SetSiblingIndex(siblingIndex);
			Image bg = NewImage("Background", _root, null);
			if (bg == null)
			{
				return;
			}
			Stretch(bg.rectTransform);
			bg.color = background;
			List<KeyValuePair<string, Rect>> layout = LoadLayout();
			Dictionary<string, string> parents = new Dictionary<string, string>();
			parents.Add("Cut01_Trail", "Cut01_Panel");
			parents.Add("Cut01_Can", "Cut01_Panel");
			parents.Add("Room_Ytube", "Room");
			if (layout == null)
			{
				return;
			}
			foreach (KeyValuePair<string, Rect> entry in layout)
			{
				string name = entry.Key;
				if (name.StartsWith("Heart_"))
				{
					continue;
				}
				RectTransform parent = _root;
				Vector2 parentCenter = Vector2.zero;
				if (parents.TryGetValue(name, out string parentName) && _img.TryGetValue(parentName, out Image parentImage) && parentImage != null)
				{
					parent = parentImage.rectTransform;
					parentCenter = Layout(parentName);
				}
				Image placed = Place(name, parent, entry.Value, parentCenter);
				if (placed != null)
				{
					Hide(placed);
				}
			}
			if (_img.TryGetValue("Arin", out Image arin) && arin != null)
			{
				RectTransform mask = NewRect("HeartMask", arin.rectTransform);
				if (mask == null)
				{
					return;
				}
				Stretch(mask);
				mask.gameObject.AddComponent<RectMask2D>();
				int index = 0;
				Vector2 arinCenter = Layout("Arin");
				foreach (KeyValuePair<string, Rect> entry2 in layout)
				{
					string heartName = entry2.Key;
					if (!heartName.StartsWith("Heart_"))
					{
						continue;
					}
					Image heartImage = Place(heartName, mask, entry2.Value, arinCenter);
					if (heartImage == null)
					{
						continue;
					}
					// HYPOTHESIS: the per-heart variation formulas below were partly lost in the IL.
					// Recovered: golden-angle spread 137.5 deg with 23 deg offset, 0.618 / 0.381 / 0.27
					// fractional phases, amplitude/period lerped from the serialized Min/Max vectors.
					float angle = (index * 137.5f + 23f) * (Mathf.PI / 180f);
					Heart heart = new Heart();
					heart.rect = heartImage.rectTransform;
					heart.home = heartImage.rectTransform.anchoredPosition;
					heart.dir = new Vector2(Mathf.Cos(angle), Mathf.Sin(angle));
					float ampT = Frac(index * 0.618f);
					heart.amp = Mathf.Lerp(heartAmplitude.x, heartAmplitude.y, ampT);
					float periodT = Frac(index * 0.381f + 0.2f);
					heart.period = Mathf.Lerp(heartPeriod.x, heartPeriod.y, periodT);
					heart.phase = Frac(index * 0.27f) * Mathf.PI * 2f;
					_hearts.Add(heart);
					SetAlpha(heartImage, 0f);
					index++;
				}
			}
			_black = NewImage("Black", _root, null);
			if (_black == null)
			{
				return;
			}
			Stretch(_black.rectTransform);
			// HYPOTHESIS: full-screen black overlay starts fully transparent.
			_black.color = new Color(0f, 0f, 0f, 0f);
		}

		public void OnLine(int line)
		{
			if (_root == null)
			{
				return;
			}
			if (line == canLine)
			{
				StartCoroutine(CanHit());
			}
			if (line == 6)
			{
				Pop("Cut02");
			}
			if (line == classmatesLine)
			{
				Pop("Cut03");
			}
			if (line == 10)
			{
				Pop("Cut1");
			}
			if (line == schoolOffLine)
			{
				StartCoroutine(OffInOrder("Cut1", "Cut03", "Cut02", "Cut01_Panel"));
			}
			if (line == roomLine)
			{
				Pop("Room");
				Show("Room_Ytube");
			}
			if (line == 19)
			{
				Pop("Room_fap");
			}
			if (line == ytubeOffLine)
			{
				FadeOut("Room_Ytube", 0.2f);
			}
			if (line == arinLine)
			{
				StartCoroutine(ArinIn());
			}
			for (int i = 0; i < darkenLines.Length; i++)
			{
				if (line != darkenLines[i])
				{
					continue;
				}
				if (i < darkenAlpha.Length)
				{
					Tween(_black, FadeImage(_black, darkenAlpha[i], darkenTime));
				}
				if (_sound != null && i < bgmVolume.Length)
				{
					Tween(_sound, FadeBgm(_sound, bgmVolume[i], darkenTime));
				}
			}
		}

		// HYPOTHESIS: CanHit's fall/bounce easing and the can spin/alpha ramp were partly lost in
		// the IL (only the Vector2.Lerp call, the 1-u / 1-(1-u) shapes and values 4, 0.2, 1 survive).
		private IEnumerator CanHit()
		{
			if (_root == null)
			{
				yield break;
			}
			if (!_img.TryGetValue("Cut01_Panel", out Image panel) || !_img.TryGetValue("Cut01_Can", out Image can) || !_img.TryGetValue("Cut01_Trail", out Image trail))
			{
				yield break;
			}
			if (can != null)
			{
				can.gameObject.SetActive(true);
				SetGroupAlpha(can, 1f);
				SetAlpha(can, 0f);
			}
			if (trail != null)
			{
				trail.gameObject.SetActive(true);
				SetGroupAlpha(trail, 1f);
				SetAlpha(trail, 0f);
			}
			Pop("Cut01_Panel");
			yield return new WaitForSeconds(canDelay);
			RectTransform crt = can != null ? can.rectTransform : null;
			Vector2 panelCenter = Layout("Cut01_Panel");
			Vector2 start = canStart - panelCenter;
			Vector2 impact = canImpact - panelCenter;
			Vector2 end = Layout("Cut01_Can") - panelCenter;
			float t = 0f;
			while (t < canFall)
			{
				t += Time.deltaTime;
				float p = Mathf.Clamp01(t / canFall);
				float eased = p * p;
				Vector2 pos = Vector2.Lerp(start, impact, eased);
				if (crt != null)
				{
					crt.anchoredPosition = pos;
					crt.localEulerAngles = new Vector3(0f, 0f, Mathf.Lerp(0f, -360f, eased));
				}
				SetAlpha(can, Mathf.Clamp01(p * 4f));
				yield return null;
			}
			t = 0f;
			while (t < canBounce)
			{
				t += Time.deltaTime;
				float p = Mathf.Clamp01(t / canBounce);
				float eased = 1f - (1f - p) * (1f - p);
				Vector2 pos = Vector2.Lerp(impact, end, eased);
				if (crt != null)
				{
					crt.anchoredPosition = pos;
					crt.localEulerAngles = Vector3.zero;
				}
				yield return null;
			}
			if (crt != null)
			{
				crt.anchoredPosition = end;
				crt.localEulerAngles = Vector3.zero;
			}
			if (panel != null)
			{
				StartCoroutine(Shake(panel.rectTransform, Layout("Cut01_Panel")));
			}
			if (trail != null)
			{
				Tween(trail, FadeImage(trail, 1f, 0.2f));
			}
		}

		// HYPOTHESIS: shake waveform frequencies (90 / 70 from IL) and decay shape are inferred.
		private IEnumerator Shake(RectTransform rt, Vector2 home)
		{
			float t = 0f;
			while (t < shakeTime)
			{
				t += Time.deltaTime;
				float u = Mathf.Clamp01(t / shakeTime);
				float decay = 1f - u;
				float ox = Mathf.Sin(t * 90f) * shakeAmount * decay;
				float oy = Mathf.Sin(t * 70f) * shakeAmount * decay;
				if (rt != null)
				{
					rt.anchoredPosition = home + new Vector2(ox, oy);
				}
				yield return null;
			}
			if (rt != null)
			{
				rt.anchoredPosition = home;
			}
		}

		private IEnumerator OffInOrder(params string[] names)
		{
			foreach (string name in names)
			{
				FadeOut(name, offTime);
				yield return new WaitForSeconds(offInterval);
			}
		}

		private IEnumerator ArinIn()
		{
			foreach (Heart heart in _hearts)
			{
				Image heartImage = heart.rect != null ? heart.rect.GetComponent<Image>() : null;
				if (heartImage != null)
				{
					Tween(heartImage, FadeImage(heartImage, 1f, 0.3f));
				}
				yield return new WaitForSeconds(heartStagger);
			}
			Pop("Arin");
			foreach (Heart heart in _hearts)
			{
				Image heartImage2 = heart.rect != null ? heart.rect.GetComponent<Image>() : null;
				if (heartImage2 != null)
				{
					SetAlpha(heartImage2, 0f);
				}
			}
			_heartsOn = true;
			yield return new WaitForSeconds(popTime);
		}

		// HYPOTHESIS: most Mathf calls and operand loads in Update were lost in the IL. Recovered:
		// it runs only while _heartsOn, samples Time.time, and drives each Heart's anchoredPosition,
		// localEulerAngles and localScale from amp/period/phase/dir plus the 0.7/1.3 factors and
		// heartTilt/heartPulse fields. The exact waveform below is an inferred reconstruction.
		private void Update()
		{
			if (!_heartsOn)
			{
				return;
			}
			float time = Time.time;
			foreach (Heart heart in _hearts)
			{
				if (heart == null || heart.rect == null)
				{
					continue;
				}
				float period = Mathf.Max(0.0001f, heart.period);
				float phase = time / period * Mathf.PI * 2f + heart.phase;
				float s = Mathf.Sin(phase);
				float c = Mathf.Cos(phase);
				Vector2 offset = new Vector2(heart.dir.x * s * heart.amp, heart.dir.y * c * heart.amp);
				heart.rect.anchoredPosition = heart.home + offset;
				float tilt = Mathf.Sin(phase * 0.7f + 1.3f) * heartTilt;
				heart.rect.localEulerAngles = new Vector3(0f, 0f, tilt);
				float pulse = 1f + Mathf.Sin(phase) * heartPulse;
				heart.rect.localScale = new Vector3(pulse, pulse, 1f);
			}
		}

		private void Pop(string name)
		{
			if (_img.TryGetValue(name, out Image img) && img != null)
			{
				img.gameObject.SetActive(true);
				Tween(img, PopIn(img));
			}
		}

		private void Show(string name)
		{
			if (_img.TryGetValue(name, out Image img) && img != null)
			{
				img.gameObject.SetActive(true);
				CanvasGroup group = img.GetComponent<CanvasGroup>();
				if (group == null)
				{
					group = img.gameObject.AddComponent<CanvasGroup>();
				}
				if (group != null)
				{
					group.blocksRaycasts = false;
					group.alpha = 1f;
				}
			}
		}

		private void FadeOut(string name, float time)
		{
			if (_img.TryGetValue(name, out Image img) && img != null && img.gameObject.activeSelf)
			{
				Tween(img, FadeGroup(img, 0f, time, true));
			}
		}

		// HYPOTHESIS: the pop easing and scale interpolation were partly lost (popScale = 1.04 survives).
		private IEnumerator PopIn(Image img)
		{
			if (img == null)
			{
				yield break;
			}
			RectTransform rt = img.rectTransform;
			float t = 0f;
			while (t < popTime)
			{
				t += Time.deltaTime;
				float p = Mathf.Clamp01(t / popTime);
				float eased = 1f - (1f - p) * (1f - p);
				SetGroupAlpha(img, eased);
				if (rt != null)
				{
					rt.localScale = Vector3.one * Mathf.LerpUnclamped(popScale, 1f, eased);
				}
				yield return null;
			}
			SetGroupAlpha(img, 1f);
			if (rt != null)
			{
				rt.localScale = Vector3.one;
			}
		}

		private IEnumerator FadeGroup(Image img, float to, float time, bool deactivate)
		{
			CanvasGroup group = Group(img);
			if (group == null)
			{
				yield break;
			}
			float from = group.alpha;
			float t = 0f;
			while (t < time)
			{
				t += Time.deltaTime;
				float p = Mathf.Clamp01(t / time);
				group.alpha = from + (to - from) * p;
				yield return null;
			}
			group.alpha = to;
			if (deactivate && to <= 0f && img != null)
			{
				img.gameObject.SetActive(false);
			}
		}

		private static IEnumerator FadeImage(Image img, float to, float time)
		{
			if (img == null)
			{
				yield break;
			}
			float from = img.color.a;
			float t = 0f;
			while (t < time)
			{
				t += Time.deltaTime;
				float p = Mathf.Clamp01(t / time);
				SetAlpha(img, from + (to - from) * p);
				yield return null;
			}
			SetAlpha(img, to);
		}

		private static IEnumerator FadeBgm(SoundManager sound, float to, float time)
		{
			if (sound == null)
			{
				yield break;
			}
			float from = sound.bgmFade;
			float t = 0f;
			while (t < time)
			{
				t += Time.deltaTime;
				float p = Mathf.Clamp01(t / time);
				sound.bgmFade = from + (to - from) * p;
				yield return null;
			}
			sound.bgmFade = to;
		}

		private void Tween(UnityEngine.Object target, IEnumerator routine)
		{
			if (target != null && _tweens.TryGetValue(target, out Coroutine running) && running != null)
			{
				StopCoroutine(running);
			}
			Coroutine started = StartCoroutine(routine);
			if (target != null)
			{
				_tweens[target] = started;
			}
		}

		private void Hide(Image img)
		{
			CanvasGroup group = Group(img);
			if (group != null)
			{
				group.alpha = 0f;
			}
			if (img != null)
			{
				img.gameObject.SetActive(false);
			}
		}

		private static CanvasGroup Group(Image img)
		{
			if (img == null)
			{
				return null;
			}
			CanvasGroup group = img.GetComponent<CanvasGroup>();
			if (group == null)
			{
				group = img.gameObject.AddComponent<CanvasGroup>();
			}
			if (group != null)
			{
				group.blocksRaycasts = false;
			}
			return group;
		}

		private static void SetGroupAlpha(Image img, float a)
		{
			CanvasGroup group = Group(img);
			if (group != null)
			{
				group.alpha = a;
			}
		}

		private Vector2 Layout(string name)
		{
			if (_layout != null && _layout.TryGetValue(name, out Rect rect))
			{
				return rect.center;
			}
			return Vector2.zero;
		}

		// HYPOTHESIS: rect construction (centre minus half extents) is inferred from the surviving
		// x - w*0.5 / y - h*0.5 float operations; tuple widths/heights are lost in the binary IL.
		private List<KeyValuePair<string, Rect>> LoadLayout()
		{
			List<KeyValuePair<string, Rect>> list = new List<KeyValuePair<string, Rect>>();
			foreach ((string name, float x, float y, float w, float h) cut in CutLayout)
			{
				Rect rect = new Rect(cut.x - cut.w * 0.5f, cut.y - cut.h * 0.5f, cut.w, cut.h);
				if (_layout != null)
				{
					_layout[cut.name] = rect;
				}
				list.Add(new KeyValuePair<string, Rect>(cut.name, rect));
			}
			return list;
		}

		// HYPOTHESIS: Place sets pivot/anchors to the parent centre, size from the layout rect and
		// anchoredPosition = rect centre - parentCenter (the IL loads of those values were lost).
		private Image Place(string name, RectTransform parent, Rect rect, Vector2 parentCenter)
		{
			string path = ArtDir + name;
			Sprite sprite = Resources.Load<Sprite>(path);
			if (sprite == null)
			{
				Debug.LogWarning("[OpeningCuts] Missing sprite Resources/" + ArtDir + name);
				return null;
			}
			Image img = NewImage(name, parent, sprite);
			if (img == null)
			{
				return null;
			}
			RectTransform rt = img.rectTransform;
			if (rt == null)
			{
				return null;
			}
			Vector2 anchor = new Vector2(0.5f, 0.5f);
			rt.pivot = anchor;
			rt.anchorMax = anchor;
			rt.anchorMin = anchor;
			rt.sizeDelta = new Vector2(rect.width, rect.height);
			rt.anchoredPosition = rect.center - parentCenter;
			if (_img != null)
			{
				_img[name] = img;
			}
			return img;
		}

		private static float Frac(float v)
		{
			return v - Mathf.Floor(v);
		}

		private static RectTransform NewRect(string name, Transform parent)
		{
			if (parent == null)
			{
				return null;
			}
			GameObject go = new GameObject(name, typeof(RectTransform));
			RectTransform rt = go.GetComponent<RectTransform>();
			if (rt == null)
			{
				return null;
			}
			rt.SetParent(parent, false);
			return rt;
		}

		private static Image NewImage(string name, Transform parent, Sprite sprite)
		{
			RectTransform rt = NewRect(name, parent);
			if (rt == null)
			{
				return null;
			}
			Image img = rt.gameObject.AddComponent<Image>();
			if (img == null)
			{
				return null;
			}
			img.sprite = sprite;
			img.raycastTarget = false;
			return img;
		}

		private static void SetAlpha(Image img, float a)
		{
			if (img != null)
			{
				Color color = img.color;
				color.a = a;
				img.color = color;
			}
		}

		private static void Stretch(RectTransform rt)
		{
			if (rt == null)
			{
				return;
			}
			rt.anchorMin = Vector2.zero;
			rt.anchorMax = Vector2.one;
			rt.offsetMin = Vector2.zero;
			rt.offsetMax = Vector2.zero;
		}
	}
}

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.UI;

public class MTimingBar : MonoBehaviour
{
	public struct Zone
	{
		public float start;

		public float end;

		public Color color;

		public string labelKey;
	}

	[CompilerGenerated]
	private sealed class _003CRun_003Ed__17 : IEnumerator<object>, IEnumerator, IDisposable
	{
		public int _003C_003E1__state;

		private object _003C_003E2__current;

		public MTimingBar _003C_003E4__this;

		public string titleKey;

		public List<Zone> zones;

		public float speed;

		public float speedVariance;

		private float _003Cwidth_003E5__2;

		private float _003Cinset_003E5__3;

		private float _003Csweep_003E5__4;

		private bool _003Cforward_003E5__5;

		private float _003CsweepSpeed_003E5__6;

		private Image _003Chit_003E5__7;

		private Color _003CbaseColor_003E5__8;

		private float _003Cf_003E5__9;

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
		public _003CRun_003Ed__17(int _003C_003E1__state)
		{
			this._003C_003E1__state = _003C_003E1__state;
		}

		[DebuggerHidden]
		void IDisposable.Dispose()
		{
		}

		private bool MoveNext()
		{
			MTimingBar mTimingBar = _003C_003E4__this;
			if (_003C_003E1__state == 4)
			{
				_003C_003E1__state = -1;
				mTimingBar.gameObject.SetActive(false);
				return false;
			}
			if (_003C_003E1__state == 0)
			{
				_003C_003E1__state = -1;
				mTimingBar.titleKey = titleKey;
				mTimingBar.SetZones(zones);
				mTimingBar.ApplyTexts();
				mTimingBar.gameObject.SetActive(true);
				mTimingBar.transform.SetAsLastSibling();
				_003C_003E2__current = null;
				_003C_003E1__state = 1;
				return true;
			}
			if (_003C_003E1__state == 3)
			{
				_003C_003E1__state = -1;
				_003Cf_003E5__9 += Time.deltaTime;
				goto FlashIteration;
			}
			if (_003C_003E1__state == 1)
			{
				_003C_003E1__state = -1;
				_003Cwidth_003E5__2 = mTimingBar.zoneRoot.rect.width;
				_003Cinset_003E5__3 = 4f;
				_003Cforward_003E5__5 = true;
				_003CsweepSpeed_003E5__6 = UnityEngine.Random.Range(1f - speedVariance, 1f + speedVariance) * speed;
			}
			else if (_003C_003E1__state == 2)
			{
				_003C_003E1__state = -1;
			}
			else
			{
				return false;
			}
			_003Csweep_003E5__4 += Time.deltaTime * _003CsweepSpeed_003E5__6;
			if (_003Csweep_003E5__4 >= 1f)
			{
				_003Cforward_003E5__5 = !_003Cforward_003E5__5;
				_003Csweep_003E5__4 -= 1f;
				_003CsweepSpeed_003E5__6 = UnityEngine.Random.Range(1f - speedVariance, 1f + speedVariance) * speed;
			}
			float sweep = Mathf.Clamp01(_003Csweep_003E5__4);
			float t = 0.5f - Mathf.Cos(sweep * Mathf.PI) * 0.5f;
			if (!_003Cforward_003E5__5)
			{
				t = 1f - t;
			}
			float x = Mathf.Lerp(_003Cinset_003E5__3, _003Cwidth_003E5__2 - _003Cinset_003E5__3, t);
			mTimingBar.needle.anchoredPosition = new Vector2(x, 0f);
			if (!Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.Space))
			{
				_003C_003E2__current = null;
				_003C_003E1__state = 2;
				return true;
			}
			mTimingBar.Result = -1;
			for (int i = 0; i < zones.Count; i++)
			{
				Zone zone = zones[i];
				if (t >= zone.start && t <= zone.end)
				{
					mTimingBar.Result = i;
				}
			}
			if (mTimingBar.Result < 0)
			{
				_003C_003E2__current = new WaitForSeconds(0.3f);
				_003C_003E1__state = 4;
				return true;
			}
			_003Chit_003E5__7 = mTimingBar.zoneObjects[mTimingBar.Result].GetComponent<Image>();
			_003CbaseColor_003E5__8 = _003Chit_003E5__7.color;
			_003Cf_003E5__9 = 0f;
			FlashIteration:
			if (_003Cf_003E5__9 < 0.45f)
			{
				float k = Mathf.Clamp01(_003Cf_003E5__9 / 0.45f);
				_003Chit_003E5__7.color = Color.Lerp(_003CbaseColor_003E5__8, Color.white, k);
				_003C_003E2__current = null;
				_003C_003E1__state = 3;
				return true;
			}
			_003Chit_003E5__7.color = _003CbaseColor_003E5__8;
			_003Chit_003E5__7 = null;
			_003CbaseColor_003E5__8 = default(Color);
			mTimingBar.gameObject.SetActive(false);
			return false;
		}

		bool IEnumerator.MoveNext()
		{
			return MoveNext();
		}

		[DebuggerHidden]
		void IEnumerator.Reset()
		{
			throw new NotSupportedException();
		}
	}

	[CompilerGenerated]
	private int _003CResult_003Ek__BackingField;

	private RectTransform bar;

	private RectTransform zoneRoot;

	private RectTransform needle;

	private Text title;

	private string titleKey;

	private readonly List<(Text text, string key)> zoneLabels = new List<(Text, string)>();

	private readonly List<GameObject> zoneObjects = new List<GameObject>();

	public int Result
	{
		[CompilerGenerated]
		get
		{
			return _003CResult_003Ek__BackingField;
		}
		[CompilerGenerated]
		private set
		{
			_003CResult_003Ek__BackingField = value;
		}
	}

	private void Awake()
	{
		LanguageManager.OnLanguageChanged += ApplyTexts;
	}

	private void OnDestroy()
	{
		LanguageManager.OnLanguageChanged -= ApplyTexts;
	}

	private void ApplyTexts()
	{
		int language = PlayerPrefs.GetInt("Language", 0);
		Font font = LanguageManager.GetFont(language);
		if (title != null)
		{
			title.text = (string.IsNullOrEmpty(titleKey) ? "" : LanguageManager.GetText(titleKey));
			if (font != null)
			{
				title.font = font;
			}
		}
		foreach (var (text, key) in zoneLabels)
		{
			if (text != null)
			{
				text.text = LanguageManager.GetText(key);
				if (font != null)
				{
					text.font = font;
				}
			}
		}
	}

	public static MTimingBar Create(Vector2 size, Vector2 offset, Color background)
	{
		Canvas canvas = Letterbox16x9.MainCanvas();
		if (canvas == null)
		{
			return null;
		}
		GameObject gameObject = new GameObject("MTimingBar", typeof(RectTransform), typeof(Image));
		RectTransform rectTransform = gameObject.GetComponent<RectTransform>();
		rectTransform.SetParent(Letterbox16x9.ContentRoot(canvas.transform), false);
		rectTransform.anchorMin = Vector2.zero;
		rectTransform.anchorMax = Vector2.one;
		rectTransform.offsetMin = Vector2.zero;
		rectTransform.offsetMax = Vector2.zero;
		Image component = gameObject.GetComponent<Image>();
		component.color = background;
		Canvas canvas2 = gameObject.AddComponent<Canvas>();
		canvas2.overrideSorting = true;
		canvas2.sortingOrder = 100;
		gameObject.AddComponent<GraphicRaycaster>();
		MTimingBar mTimingBar = gameObject.AddComponent<MTimingBar>();
		mTimingBar.Build(size, offset, background);
		gameObject.SetActive(false);
		return mTimingBar;
	}

	private void Build(Vector2 size, Vector2 offset, Color background)
	{
		GameObject barObject = new GameObject("Bar", typeof(RectTransform), typeof(Image));
		bar = barObject.GetComponent<RectTransform>();
		bar.SetParent(transform, false);
		bar.sizeDelta = size;
		bar.anchoredPosition = offset;
		Image barImage = barObject.GetComponent<Image>();
		RoundedSprite.Apply(barImage, 6f, false);
		barImage.color = background;
		barImage.raycastTarget = false;
		GameObject zonesObject = new GameObject("Zones", typeof(RectTransform));
		zoneRoot = zonesObject.GetComponent<RectTransform>();
		zoneRoot.SetParent(bar, false);
		zoneRoot.anchorMin = Vector2.zero;
		zoneRoot.anchorMax = Vector2.one;
		zoneRoot.offsetMin = Vector2.zero;
		zoneRoot.offsetMax = Vector2.zero;
		GameObject needleObject = new GameObject("Needle", typeof(RectTransform), typeof(Image));
		needle = needleObject.GetComponent<RectTransform>();
		needle.SetParent(bar, false);
		needle.anchorMin = new Vector2(0f, 0.5f);
		needle.anchorMax = new Vector2(0f, 0.5f);
		needle.sizeDelta = new Vector2(4f, 18f);
		Image needleImage = needleObject.GetComponent<Image>();
		needleImage.color = Color.white;
		needleImage.raycastTarget = false;
		Outline needleOutline = needleObject.AddComponent<Outline>();
		needleOutline.effectColor = Color.black;
		title = NewText("Title", bar, 30, Color.white, TextAnchor.MiddleCenter);
		RectTransform titleRect = title.rectTransform;
		titleRect.anchorMin = Vector2.zero;
		titleRect.anchorMax = Vector2.one;
		titleRect.pivot = new Vector2(0.5f, 0.5f);
		titleRect.sizeDelta = Vector2.zero;
		titleRect.anchoredPosition = Vector2.zero;
		title.fontStyle = FontStyle.Bold;
		Outline titleOutline = title.gameObject.AddComponent<Outline>();
		titleOutline.effectColor = Color.black;
	}

	[IteratorStateMachine(typeof(_003CRun_003Ed__17))]
	public IEnumerator Run(List<Zone> zones, float speed, string titleKey = null, float speedVariance = 0.25f)
	{
		_003CRun_003Ed__17 obj = new _003CRun_003Ed__17(0);
		obj._003C_003E1__state = 0;
		obj._003C_003E4__this = this;
		obj.zones = zones;
		obj.speed = speed;
		obj.titleKey = titleKey;
		obj.speedVariance = speedVariance;
		return obj;
	}

	private void SetZones(List<Zone> zones)
	{
		for (int i = 0; i < zoneObjects.Count; i++)
		{
			UnityEngine.Object.Destroy(zoneObjects[i]);
		}
		zoneObjects.Clear();
		zoneLabels.Clear();
		foreach (Zone zone in zones)
		{
			GameObject zoneObject = new GameObject("Zone", typeof(RectTransform), typeof(Image));
			RectTransform zoneRect = zoneObject.GetComponent<RectTransform>();
			zoneRect.SetParent(zoneRoot, false);
			zoneRect.anchorMin = new Vector2(zone.start, 0f);
			zoneRect.anchorMax = new Vector2(zone.end, 1f);
			zoneRect.offsetMin = Vector2.zero;
			zoneRect.offsetMax = Vector2.zero;
			Image zoneImage = zoneObject.GetComponent<Image>();
			zoneImage.color = zone.color;
			zoneImage.raycastTarget = false;
			zoneObjects.Add(zoneObject);
			if (!string.IsNullOrEmpty(zone.labelKey))
			{
				Text label = NewText("Label", zoneRect, 22, zone.color, TextAnchor.MiddleCenter);
				RectTransform labelRect = label.rectTransform;
				labelRect.anchorMin = Vector2.zero;
				labelRect.anchorMax = Vector2.one;
				labelRect.pivot = new Vector2(0.5f, 0.5f);
				labelRect.sizeDelta = Vector2.zero;
				labelRect.anchoredPosition = Vector2.zero;
				zoneLabels.Add((label, zone.labelKey));
				Outline labelOutline = label.gameObject.AddComponent<Outline>();
				labelOutline.effectColor = Color.black;
			}
		}
		needle.SetAsLastSibling();
	}

	private static Text NewText(string name, Transform parent, int size, Color color, TextAnchor alignment)
	{
		GameObject gameObject = new GameObject(name, typeof(RectTransform), typeof(Text));
		RectTransform rectTransform = gameObject.GetComponent<RectTransform>();
		rectTransform.SetParent(parent, false);
		Text component = gameObject.GetComponent<Text>();
		component.fontSize = size;
		component.color = color;
		component.alignment = alignment;
		component.horizontalOverflow = HorizontalWrapMode.Overflow;
		component.verticalOverflow = VerticalWrapMode.Overflow;
		component.raycastTarget = false;
		return component;
	}

	private static void Stretch(RectTransform rect, float inset)
	{
		rect.anchorMin = Vector2.zero;
		rect.anchorMax = Vector2.one;
		rect.offsetMin = new Vector2(inset, inset);
		rect.offsetMax = new Vector2(-inset, -inset);
	}
}

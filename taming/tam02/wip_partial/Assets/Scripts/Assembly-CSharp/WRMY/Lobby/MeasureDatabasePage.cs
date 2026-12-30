using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;
using Debug = UnityEngine.Debug;

namespace WRMY.Lobby
{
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
			public int _003C_003E1__state;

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
				((IDisposable)this).Dispose();
				this._003C_003E1__state = _003C_003E1__state;
			}

			[DebuggerHidden]
			void IDisposable.Dispose()
			{
			}

			private bool MoveNext()
			{
				//IL_003b: Expected I4, but got I8
				//IL_0081: Expected I4, but got I8
				//IL_01cd: Expected I4, but got Obj
				MeasureDatabasePage measureDatabasePage = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = 0f;
					_003CShakeRoutine_003Ed__49 obj = this;
				}
				else
				{
					if (_003C_003E1__state != 1)
					{
						return false;
					}
					_003C_003E1__state = -1;
					float unscaledDeltaTime = Time.unscaledDeltaTime;
					float num = unscaledDeltaTime + _003Ct_003E5__2;
					_003Ct_003E5__2 = num;
					_003CShakeRoutine_003Ed__49 obj = null;
				}
				Vector2 anchoredPosition = default;
				if (0.45f > _003Ct_003E5__2)
				{
					if ((object)_003C_003E4__this != null)
					{
						float num2 = _003Ct_003E5__2 * 55f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						if ((object)file != null)
						{
							file.anchoredPosition = anchoredPosition;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
				}
				else if ((object)_003C_003E4__this != null && (object)file != null)
				{
					file.anchoredPosition = anchoredPosition;
					measureDatabasePage._shake = null;
					measureDatabasePage._shaking = null;
					return false;
				}
				NullReferenceException ex = new NullReferenceException();
				return (byte)(int)ex != 0;
			}

			bool IEnumerator.MoveNext()
			{
				//ILSpy generated this explicit interface implementation from .override directive in MoveNext
				return this.MoveNext();
			}

			[DebuggerHidden]
			void IEnumerator.Reset()
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				NotSupportedException ex = new NotSupportedException();
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C750");
				throw ex;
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

		private static readonly Rect ClipRect;

		private static readonly Vector2 FirstCard;

		private const float CardStep = 280f;

		private const float CardW = 1059f;

		private const float CardH = 249f;

		private static readonly Color Navy;

		private static readonly Color Purple;

		private static readonly Color Pink;

		private static readonly Color Cream;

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

		private static readonly Color LockedTint;

		private readonly Dictionary<Graphic, Color> _baseColors;

		private static bool UpperOpen => EroUnlocks.IsUnlocked("measure_upper");

		private static bool LowerOpen => EroUnlocks.IsUnlocked("measure_lower");

		private void OnEnable()
		{
			if (oldContents != null)
			{
				oldContents.SetActive(value: false);
			}
			if (_root == null)
			{
				Transform transform = base.transform;
				Transform transform2 = transform.Find("Database");
				if (transform2 == null)
				{
					Font font = ((!(DataManager.instance != null)) ? null : DataManager.instance.GetCurrentFont());
					RectTransform rectTransform = CreateLayout(font);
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
			if (_shaking != null)
			{
				Vector2 anchoredPosition = default;
				_shaking.anchoredPosition = anchoredPosition;
			}
			_shaking = null;
		}

		public void Refresh()
		{
			//IL_0619: Expected Obj, but got I4
			//IL_0622: Expected Obj, but got I4
			//IL_00f9: Expected Obj, but got I4
			//IL_0102: Expected Obj, but got I4
			//IL_019f: Unknown result type (might be due to invalid IL or missing references)
			//IL_01a4: Expected Obj, but got Unknown
			//IL_0285: Expected I, but got Obj
			//IL_04ae: Unknown result type (might be due to invalid IL or missing references)
			//IL_04b3: Expected Obj, but got Unknown
			UnityEngine.Object instance = DataManager.instance;
			if (!(_root != null))
			{
				return;
			}
			Font font;
			if (DataManager.instance != null)
			{
				Font currentFont = DataManager.instance.GetCurrentFont();
				font = currentFont;
			}
			else
			{
				font = null;
			}
			if (font != null && font != _font)
			{
				_font = font;
				Text[] componentsInChildren = _root.GetComponentsInChildren<Text>(includeInactive: true);
				object obj = 0;
				object obj2 = 0;
				while ((nint)obj2 < componentsInChildren.Length)
				{
					if (componentsInChildren[obj] != _titleSmall && componentsInChildren[obj] != _titleBig)
					{
						componentsInChildren[obj].font = font;
					}
					obj++;
					obj2 = obj;
				}
			}
			FitTitleLine();
			if (DataManager.instance != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ r13_v1 (UnityEngine.Object)+28]");
				if ((nint)0 == 0)
				{
				}
			}
			Card[] cards = _cards;
			object obj3 = 0;
			object obj4 = 0;
			int num2 = default;
			while ((nint)obj4 < cards.Length)
			{
				Card card = cards[obj3];
				UnityEngine.Object nameLabel = card.nameLabel;
				string text = UIText.Get("measure.name");
				if (card.nameLabel != null)
				{
					nint num = (nint)nameLabel;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v967 @ r8_v23 (Il2CppClass<UnityEngine.Object>)+5E8] (should have been resolved before IL gen)");
				}
				string s;
				if (card.locked)
				{
					s = "-";
				}
				else
				{
					string text2 = UIText.Get("measure.arin");
					s = text2;
				}
				Set(card.name, s);
				if (card.name != null)
				{
					int language = UIText.Language;
					bool flag = language == 0;
					int fontSize = 45;
					if (!flag)
					{
						fontSize = card.nameSize;
					}
					card.name.fontSize = fontSize;
				}
				string s2 = UIText.Get("measure.sex");
				Set(card.sexLabel, s2);
				string s3;
				if (card.locked)
				{
					s3 = "-";
				}
				else
				{
					string text3 = UIText.Get("measure.female");
					s3 = text3;
				}
				Set(card.sex, s3);
				string s4 = UIText.Get("measure.age");
				Set(card.ageLabel, s4);
				string s5;
				if (card.locked)
				{
					s5 = "-";
				}
				else
				{
					string text4 = num2.ToString();
					s5 = text4;
				}
				Set(card.age, s5);
				string s6 = UIText.Get("measure.data_upper");
				Set(card.upper, s6);
				string s7 = UIText.Get("measure.data_lower");
				Set(card.lower, s7);
				obj3++;
				obj4 = obj3;
			}
			Card[] cards2 = _cards;
			Text label;
			if (cards2.Length != 0)
			{
				Card card2 = cards2[0];
				label = card2.upper;
			}
			else
			{
				label = null;
			}
			bool open = EroUnlocks.IsUnlocked("measure_upper");
			Tint(_upperFile, label, open);
			Card[] cards3 = _cards;
			Text label2;
			if (cards3.Length != 0)
			{
				Card card3 = cards3[0];
				label2 = card3.lower;
			}
			else
			{
				label2 = null;
			}
			bool open2 = EroUnlocks.IsUnlocked("measure_lower");
			Tint(_lowerFile, label2, open2);
		}

		private static void Set(Text t, string s)
		{
			if (t != null)
			{
				t.text = s;
			}
		}

		private unsafe void FitTitleLine()
		{
			//IL_008f: Expected VT, but got Ref
			//IL_00bb: Expected VT, but got Ref
			Vector3 vector2 = default;
			Vector2 vector4 = default;
			float num3;
			do
			{
				if (!(_titleBig != null) || !(_titleLine != null))
				{
					return;
				}
				Vector3[] fourCornersArray = new Vector3[4];
				RectTransform rectTransform = _titleBig.rectTransform;
				rectTransform.GetWorldCorners(fourCornersArray);
				Vector3 vector = _root.InverseTransformPoint((Vector3)(&vector2));
				_titleLine.GetWorldCorners(fourCornersArray);
				Vector3 vector3 = _root.InverseTransformPoint((Vector3)(&vector2));
				float preferredWidth = _titleBig.preferredWidth;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v243 @ rax_v7 (UnityEngine.Vector3[])+38]");
				float num = 0f + vector.x;
				float num2 = num + 28f;
				_titleLine.pivot = vector4;
				_titleLine.anchorMax = vector4;
				_titleLine.anchorMin = vector4;
				Vector2 anchoredPosition = _titleLine.anchoredPosition;
				_titleLine.anchoredPosition = vector4;
				Vector2 sizeDelta = _titleLine.sizeDelta;
				num3 = vector3.x - num2;
			}
			while (0f < num3);
			_titleLine.sizeDelta = vector4;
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

		private unsafe void Tint(RectTransform file, Text label, bool open)
		{
			//IL_012d: Expected VT, but got I4
			//IL_0136: Expected VT, but got I4
			//IL_00e3: Expected Obj, but got I
			//IL_02e8: Unknown result type (might be due to invalid IL or missing references)
			//IL_02ed: Expected Obj, but got Unknown
			//IL_01e0: Expected I, but got Obj
			//IL_02ff: Expected Obj, but got VT
			//IL_030d: Expected Obj, but got VT
			//IL_01f7: Expected VT, but got Obj
			//IL_0213: Expected VT, but got Ref
			//IL_021b: Expected VT, but got Obj
			//IL_0223: Expected VT, but got Obj
			//IL_0261: Expected I, but got Obj
			Graphic[] array = new Graphic[2];
			Image image;
			if (file != null)
			{
				Image component = file.GetComponent<Image>();
				image = component;
			}
			else
			{
				image = null;
			}
			if ((object)image != null)
			{
				object obj = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj2 = default;
				if (obj2 == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					Text text = default;
					throw text;
				}
			}
			array[0] = image;
			if ((object)label != null)
			{
				object obj3 = array;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v452 @ rdx_v19+40]");
				object obj4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
				object obj5 = default;
				if (obj5 == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
					object obj6 = default;
					throw obj6;
				}
			}
			array[1] = label;
			Color color = (Color)0;
			Color value = (Color)0;
			bool flag = open;
			Image image2 = null;
			object obj8 = default;
			Color color2 = default;
			Color color4 = default;
			while ((nint)image2 < array.Length)
			{
				UnityEngine.Object obj7 = array[(object)image2];
				if (array[(object)image2] != null)
				{
					bool flag2 = _baseColors.TryGetValue(array[(object)image2], out value);
					flag = false;
					if (!flag2)
					{
						nint num = (nint)obj7;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v601 @ r8_v10 (Il2CppClass<UnityEngine.Object>)+298] (should have been resolved before IL gen)");
						color = (Color)obj8;
						((Dictionary<object, Color>)(object)_baseColors)[(object)array[(object)image2]] = (Color)(&color2);
						color2 = (Color)obj8;
						value = (Color)obj8;
						flag = false;
					}
					Color color3;
					if (open)
					{
						color3 = value;
					}
					else
					{
						object obj9 = color4 * color4;
						object obj10 = color4 * color4;
						color3 = color4;
						color2 = color4;
						color = color4;
					}
					nint num2 = (nint)obj7;
					Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v715 @ r8_v8 (Il2CppClass<UnityEngine.Object>)+2A8] (should have been resolved before IL gen)");
					color2 = color3;
				}
				image2 = (Image)(image2 + 1);
			}
		}

		private void Shake(RectTransform file)
		{
			if (!(file != null))
			{
				return;
			}
			if (_shake != null)
			{
				StopCoroutine(_shake);
				if (_shaking != null)
				{
					Vector2 anchoredPosition = default;
					_shaking.anchoredPosition = anchoredPosition;
				}
			}
			_shaking = file;
			Vector2 anchoredPosition2 = file.anchoredPosition;
			_shakeHome = anchoredPosition2;
			_003CShakeRoutine_003Ed__49 obj = new _003CShakeRoutine_003Ed__49(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.file = file;
			Coroutine shake = StartCoroutine(obj);
			_shake = shake;
		}

		[IteratorStateMachine(typeof(_003CShakeRoutine_003Ed__49))]
		private IEnumerator ShakeRoutine(RectTransform file)
		{
			_003CShakeRoutine_003Ed__49 obj = new _003CShakeRoutine_003Ed__49(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			obj.file = file;
			return obj;
		}

		private void OpenDetail(int page)
		{
			MeasureDetailPage component = GetComponent<MeasureDetailPage>();
			if (component != null)
			{
				if (_root != null)
				{
					GameObject gameObject = _root.gameObject;
					gameObject.SetActive(value: false);
				}
				component.Open(page);
			}
			else
			{
				string text = name;
				string message = "[Measure] MeasureDetailPage is missing on " + text + ".";
				Debug.LogWarning(message);
			}
		}

		public void ShowList()
		{
			Transform transform = base.transform;
			Transform transform2 = transform.Find("Detail");
			if (transform2 != null)
			{
				GameObject gameObject = transform2.gameObject;
				gameObject.SetActive(value: false);
			}
			if (_root != null)
			{
				GameObject gameObject2 = _root.gameObject;
				gameObject2.SetActive(value: true);
			}
		}

		private void Bind()
		{
			//IL_0a86: Expected Obj, but got I4
			//IL_0a94: Expected I, but got Obj
			//IL_0ac2: Expected Obj, but got I4
			//IL_0ad0: Expected I, but got Obj
			//IL_0159: Expected Obj, but got I4
			//IL_027d: Expected Obj, but got I4
			//IL_0b06: Expected Obj, but got I4
			//IL_02d4: Expected Obj, but got I4
			//IL_02a0: Expected Obj, but got I4
			//IL_0312: Expected Obj, but got I4
			//IL_0323: Expected Obj, but got I4
			//IL_0b78: Expected Obj, but got I4
			//IL_0b89: Expected Obj, but got I4
			//IL_0412: Expected Obj, but got I4
			//IL_0423: Expected Obj, but got I4
			//IL_0493: Expected Obj, but got I4
			//IL_04a4: Expected Obj, but got I4
			//IL_0514: Expected Obj, but got I4
			//IL_0525: Expected Obj, but got I4
			//IL_05b4: Expected Obj, but got I4
			//IL_05c5: Expected Obj, but got I4
			//IL_06bc: Expected Obj, but got I4
			//IL_06cd: Expected Obj, but got I4
			//IL_06e3: Expected I, but got Obj
			//IL_06f3: Expected Obj, but got I
			//IL_0725: Expected Obj, but got I4
			//IL_0767: Expected Obj, but got I4
			//IL_098a: Expected Obj, but got I4
			//IL_090d: Expected Obj, but got I4
			//IL_0915: Expected Obj, but got I4
			//IL_091e: Expected Obj, but got I4
			//IL_09b2: Expected Obj, but got I4
			//IL_09ba: Expected Obj, but got I4
			//IL_09c3: Expected Obj, but got I4
			//IL_0a00: Expected Obj, but got I4
			Transform transform = base.transform;
			Transform transform2;
			Transform transform4;
			object obj;
			if ((object)transform != null)
			{
				transform2 = transform.Find("Database");
				if (!(transform2 != null))
				{
					return;
				}
				if ((object)transform2 == null)
				{
					_root = null;
					goto IL_00e6;
				}
				bool flag = (object)transform2.GetType() != typeof(RectTransform);
				Transform transform3 = null;
				if (!flag)
				{
					transform3 = transform2;
				}
				bool flag2 = (object)transform3 == null;
				transform4 = transform2;
				obj = 0;
				nint num = (nint)typeof(RectTransform);
				if (!flag2)
				{
					_root = (RectTransform)transform3;
					bool flag3 = (object)transform2.GetType() != typeof(RectTransform);
					Transform transform5 = null;
					if (!flag3)
					{
						transform5 = transform2;
					}
					bool flag4 = (object)transform5 == null;
					transform4 = transform2;
					obj = 0;
					nint num2 = (nint)typeof(RectTransform);
					if (!flag4)
					{
						goto IL_00e6;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
					num = num2;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				return;
			}
			goto IL_0a30;
			IL_0a30:
			NullReferenceException ex = new NullReferenceException();
			goto IL_0cfd;
			IL_00e6:
			_font = null;
			Text titleSmall = FindText(transform2, "TitleSmall");
			_titleSmall = titleSmall;
			Text titleBig = FindText(transform2, "TitleBig");
			_titleBig = titleBig;
			bool flag5 = (object)transform2 == null;
			transform4 = transform2;
			obj = 0;
			Transform transform8 = default;
			NullReferenceException ex2;
			Transform transform14;
			if (!flag5)
			{
				Transform transform6 = transform2.Find("TitleLine");
				bool flag6 = transform6 != null;
				bool flag7 = !flag6;
				Transform transform7 = null;
				if (!flag7)
				{
					bool flag8 = (object)transform6 == null;
					transform7 = null;
					if (!flag8)
					{
						bool flag9 = (object)transform6.GetType() != typeof(RectTransform);
						transform7 = null;
						if (!flag9)
						{
							transform7 = transform6;
						}
						bool flag10 = (object)transform7 == null;
						transform8 = transform6;
						transform4 = transform2;
						obj = 0;
						ex = (NullReferenceException)(object)typeof(RectTransform);
						if (flag10)
						{
							goto IL_0cfd;
						}
					}
				}
				_titleLine = (RectTransform)transform7;
				Transform transform9 = transform2.Find("Cards");
				Transform transform10;
				if (transform9 != null)
				{
					bool flag11 = (object)transform9 == null;
					transform8 = transform6;
					transform4 = transform2;
					obj = 0;
					if (flag11)
					{
						goto IL_0a30;
					}
					int childCount = transform9.childCount;
					transform10 = (Transform)childCount;
				}
				else
				{
					transform10 = null;
				}
				Card[] cards = new Card[(object)transform10];
				_cards = cards;
				if ((nint)transform10 <= 0)
				{
					return;
				}
				bool flag12 = (object)transform9 == null;
				transform8 = null;
				transform4 = transform10;
				obj = 0;
				object obj3 = default;
				object obj2 = obj3;
				int num3 = 0;
				if (!flag12)
				{
					object obj4 = default;
					object obj5 = default;
					while (true)
					{
						Transform child = transform9.GetChild(num3);
						Card[] cards2 = _cards;
						Card card = new Card();
						bool flag13 = card == null;
						obj3 = obj2;
						transform8 = (Transform)num3;
						transform4 = (Transform)(object)card;
						obj = 0;
						if (flag13)
						{
							break;
						}
						int num4 = num3 ^ num3;
						int num5 = num3 & num4;
						bool flag14 = num5 < 0;
						bool flag15 = num3 < 0;
						bool flag16 = num3 == 0;
						bool flag17 = flag15 == flag14;
						bool flag18 = !flag16;
						nint cachedPtr = ((flag18 & flag17) ? 1 : 0);
						((UnityEngine.Object)(object)card).m_CachedPtr = cachedPtr;
						bool flag19 = (object)child == null;
						obj3 = obj2;
						transform8 = (Transform)num3;
						transform4 = (Transform)(object)card;
						obj = 0;
						if (flag19)
						{
							break;
						}
						Transform transform11 = child.Find("NameLabel");
						if (transform11 != null)
						{
							bool flag20 = (object)transform11 == null;
							obj3 = obj2;
							transform8 = (Transform)num3;
							transform4 = (Transform)(object)card;
							obj = 0;
							if (flag20)
							{
								break;
							}
							Text component = transform11.GetComponent<Text>();
						}
						else
						{
							Text component = null;
						}
						Transform transform12 = child.Find("Name");
						if (transform12 != null)
						{
							bool flag21 = (object)transform12 == null;
							obj3 = obj2;
							transform8 = (Transform)num3;
							transform4 = (Transform)(object)card;
							obj = 0;
							if (flag21)
							{
								break;
							}
							Text component2 = transform12.GetComponent<Text>();
						}
						else
						{
							Text component2 = null;
						}
						Transform transform13 = child.Find("Name");
						Text text;
						if (transform13 != null)
						{
							bool flag22 = (object)transform13 == null;
							obj3 = obj2;
							transform8 = (Transform)num3;
							transform4 = (Transform)(object)card;
							obj = 0;
							if (flag22)
							{
								break;
							}
							Text component3 = transform13.GetComponent<Text>();
							text = component3;
						}
						else
						{
							text = null;
						}
						if (text != null)
						{
							Text text2 = FindText(child, "Name");
							bool flag23 = (object)text2 == null;
							obj3 = obj2;
							transform8 = (Transform)num3;
							transform4 = (Transform)(object)card;
							obj = 0;
							if (flag23)
							{
								break;
							}
							int fontSize = text2.fontSize;
						}
						else
						{
							int fontSize = 52;
						}
						Text text3 = FindText(child, "Sex/Label");
						Text text4 = FindText(child, "Sex/Value");
						Text text5 = FindText(child, "Age/Label");
						Text text6 = FindText(child, "Age/Value");
						Text text7 = FindText(child, "UpperLabel");
						Text text8 = FindText(child, "LowerLabel");
						bool flag24 = _cards == null;
						obj3 = obj2;
						transform8 = (Transform)num3;
						transform4 = (Transform)(object)card;
						obj = 0;
						if (flag24)
						{
							break;
						}
						nint num6 = (nint)cards2;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1181 @ rdx_v58 (Il2CppClass<Card[]>)+40]");
						ex2 = (NullReferenceException)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						bool flag25 = obj4 == null;
						obj3 = obj2;
						transform4 = (Transform)(object)card;
						obj = 0;
						transform14 = (Transform)(object)card;
						if (!flag25)
						{
							bool flag26 = num3 >= cards2.Length;
							obj3 = obj2;
							transform4 = (Transform)(object)card;
							obj = 0;
							transform14 = (Transform)(object)card;
							if (flag26)
							{
								goto IL_0c05;
							}
							cards2[num3] = card;
							if (num3 != 0)
							{
								goto IL_0a05;
							}
							Action onClick = OpenUpper;
							Listen(child, "Upper", onClick);
							Action onClick2 = OpenLower;
							Listen(child, "Lower", onClick2);
							Transform transform15 = child.Find("Upper");
							if ((object)transform15 == null)
							{
								_upperFile = null;
							}
							else
							{
								bool flag27 = (object)transform15.GetType() != typeof(RectTransform);
								Transform upperFile = null;
								if (!flag27)
								{
									upperFile = transform15;
								}
								_upperFile = (RectTransform)upperFile;
								if ((object)transform15.GetType() == typeof(RectTransform))
								{
									goto IL_0c72;
								}
							}
							Transform transform16 = child.Find("Lower");
							if ((object)transform16 == null)
							{
								_lowerFile = null;
							}
							else
							{
								bool flag28 = (object)transform16.GetType() != typeof(RectTransform);
								Transform lowerFile = null;
								if (!flag28)
								{
									lowerFile = transform16;
								}
								_lowerFile = (RectTransform)lowerFile;
								if ((object)transform16.GetType() == typeof(RectTransform))
								{
									continue;
								}
							}
							goto IL_0c72;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						throw obj5;
						IL_0a05:
						num3++;
						if (num3 >= (nint)transform10)
						{
							return;
						}
						continue;
						IL_0c72:
						transform4 = _upperFile;
						if (_upperFile != null)
						{
							bool flag29 = (object)_upperFile == null;
							obj3 = 0;
							transform8 = (Transform)num3;
							obj = 0;
							if (flag29)
							{
								break;
							}
							GameObject target = _upperFile.gameObject;
							LockedHint lockedHint = LockedHint.Add(target, "measure_upper");
						}
						transform4 = _lowerFile;
						bool flag30 = _lowerFile != null;
						bool flag31 = !flag30;
						obj2 = 0;
						if (!flag31)
						{
							bool flag32 = (object)_lowerFile == null;
							obj3 = 0;
							transform8 = (Transform)num3;
							obj = 0;
							if (flag32)
							{
								break;
							}
							GameObject target2 = _lowerFile.gameObject;
							LockedHint lockedHint2 = LockedHint.Add(target2, "measure_lower");
							obj2 = 0;
						}
						goto IL_0a05;
					}
				}
			}
			goto IL_0a30;
			IL_0cfd:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			ex2 = ex;
			transform14 = transform8;
			goto IL_0c05;
			IL_0c05:
			throw new IndexOutOfRangeException();
		}

		private static Text FindText(Transform parent, string path)
		{
			if ((object)parent != null)
			{
				Transform transform = parent.Find(path);
				if (!(transform != null))
				{
					return null;
				}
				if ((object)transform != null)
				{
					return transform.GetComponent<Text>();
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		private static void Listen(Transform card, string path, Action onClick)
		{
			// ILSpy could not decompile this member: Error decompiling @06000F2B WRMY.Lobby.MeasureDatabasePage.Listen: Index was outside the bounds of the array.
			// Please report the exception below,
			// along with the assembly it came from, at https://github.com/icsharpcode/ILSpy/issues/new
			// Error decompiling @06000F2B WRMY.Lobby.MeasureDatabasePage.Listen
			// in assembly "Assembly-CSharp"
			//  ---> System.IndexOutOfRangeException: Index was outside the bounds of the array.
			//    at Internal.Runtime.CompilerHelpers.ThrowHelpers.ThrowIndexOutOfRangeException() in offset 5
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadBlock(ImportedBlock block, CancellationToken cancellationToken) in ILReader.cs:line 523
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadInstructions(CancellationToken cancellationToken) in ILReader.cs:line 506
			//    at ICSharpCode.Decompiler.IL.ILReader.ReadIL(MethodDefinitionHandle method, MethodBodyBlock body, GenericContext genericContext, ILFunctionKind kind, CancellationToken cancellationToken) in ILReader.cs:line 726
			//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.TransformDelegateConstruction(ILInstruction value, IMethod targetMethod, ILInstruction target, IType delegateType) in DelegateConstruction.cs:line 205
			//    at ICSharpCode.Decompiler.IL.Transforms.DelegateConstruction.ICSharpCode.Decompiler.IL.Transforms.IILTransform.Run(ILFunction function, ILTransformContext context) in DelegateConstruction.cs:line 62
			//    at ICSharpCode.Decompiler.IL.ILFunction.RunTransforms(IEnumerable`1 transforms, ILTransformContext context) in ILFunction.cs:line 421
			//    at ICSharpCode.Decompiler.CSharp.CSharpDecompiler.DecompileBody(IMethod method, EntityDeclaration entityDecl, DecompileRun decompileRun, ITypeResolveContext decompilationContext, ExtensionInfo extensionInfo) in CSharpDecompiler.cs:line 2459
			// -- continuing with outer exception (ICSharpCode.Decompiler.DecompilerException) --
			// 
		}

		public RectTransform CreateLayout(Font font)
		{
			//IL_0069: Expected VT, but got Obj
			//IL_0081: Expected I, but got Obj
			//IL_06d8: Expected I, but got Obj
			//IL_00b9: Expected I, but got Obj
			//IL_015c: Expected Obj, but got I4
			//IL_0164: Expected I, but got Obj
			//IL_01a0: Expected Obj, but got I4
			//IL_01a8: Expected I, but got Obj
			//IL_0774: Expected Obj, but got I4
			//IL_077c: Expected I, but got Obj
			//IL_0220: Expected VT, but got F4
			//IL_022d: Expected VT, but got F4
			//IL_023f: Expected VT, but got F4
			//IL_024c: Expected VT, but got F4
			//IL_07ae: Expected I, but got Obj
			//IL_07ce: Expected F4, but got I
			//IL_07db: Expected VT, but got F4
			//IL_029e: Expected Obj, but got I4
			//IL_02a3: Expected I, but got Obj
			//IL_0368: Expected Obj, but got I4
			//IL_036d: Expected I, but got Obj
			//IL_03af: Expected Obj, but got I4
			//IL_03b4: Expected I, but got Obj
			//IL_082f: Expected Obj, but got F4
			//IL_082f: Expected I4, but got F4
			//IL_082f: Expected VT, but got F4
			//IL_082f: Expected I4, but got F4
			//IL_0870: Expected Obj, but got F4
			//IL_0870: Expected I4, but got F4
			//IL_0870: Expected VT, but got F4
			//IL_0870: Expected I4, but got F4
			//IL_08a7: Expected Obj, but got I4
			//IL_08af: Expected I, but got Obj
			//IL_0314: Expected Obj, but got I4
			//IL_0319: Expected I, but got Obj
			//IL_042c: Expected VT, but got F4
			//IL_042c: Expected Obj, but got F4
			//IL_0443: Expected I, but got Obj
			//IL_0463: Expected F4, but got I
			//IL_0473: Expected F4, but got I
			//IL_04c9: Expected Obj, but got I4
			//IL_04ce: Expected I, but got Obj
			//IL_051b: Expected Obj, but got I4
			//IL_0520: Expected I, but got Obj
			//IL_057d: Expected Obj, but got I4
			//IL_0582: Expected I, but got Obj
			//IL_058b: Expected Obj, but got I4
			//IL_095f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0964: Expected Obj, but got Unknown
			Transform transform = base.transform;
			bool flag = (object)transform == null;
			string text = null;
			Transform transform6;
			int siblingIndex2;
			NullReferenceException ex;
			float num7;
			float num8;
			object obj2;
			nint num2;
			if (!flag)
			{
				Transform transform2 = transform.Find("Database");
				if (!(transform2 == null))
				{
					bool flag2 = (object)transform2 == null;
					Transform transform3 = null;
					if (!flag2)
					{
						bool flag3 = (object)transform2.GetType() != typeof(RectTransform);
						transform3 = null;
						if (!flag3)
						{
							transform3 = transform2;
						}
						if ((object)transform3 == null)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
							nint num = (nint)typeof(RectTransform);
							Transform transform4 = transform2;
							goto IL_0720;
						}
					}
					return (RectTransform)transform3;
				}
				_font = font;
				Type[] array = new Type[1];
				Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
				bool flag4 = array == null;
				num2 = unchecked((nint)null);
				text = null;
				if (!flag4)
				{
					if ((object)typeFromHandle != null)
					{
						nint num3 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v837 @ rdx_v52 (Il2CppClass<System.Type[]>)+40]");
						nint num = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj = default;
						bool flag5 = obj == null;
						Transform transform4 = (Transform)(object)typeFromHandle;
						if (flag5)
						{
							goto IL_0720;
						}
					}
					if (array.Length <= 0)
					{
						goto IL_073a;
					}
					array[0] = typeFromHandle;
					GameObject gameObject = new GameObject("Database", array);
					bool flag6 = (object)gameObject == null;
					obj2 = 0;
					num2 = (nint)array;
					text = "Database";
					if (!flag6)
					{
						Transform transform5 = gameObject.transform;
						bool flag7 = (object)transform5 == null;
						obj2 = 0;
						num2 = (nint)array;
						if (!flag7)
						{
							bool flag8 = (object)transform5.GetType() != typeof(RectTransform);
							transform6 = null;
							if (!flag8)
							{
								transform6 = transform5;
							}
							bool flag9 = (object)transform6 == null;
							obj2 = 0;
							num2 = (nint)array;
							text = (string)(object)typeof(RectTransform);
							ex = (NullReferenceException)(object)transform5;
							if (flag9)
							{
								goto IL_09c4;
							}
							Transform parent = base.transform;
							transform6.SetParent(parent, worldPositionStays: false);
							float num4 = default;
							((RectTransform)transform6).pivot = (Vector2)num4;
							((RectTransform)transform6).anchorMax = (Vector2)num4;
							((RectTransform)transform6).anchorMin = (Vector2)num4;
							((RectTransform)transform6).sizeDelta = (Vector2)num4;
							nint num5 = (nint)typeof(Vector2);
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v946 @ rax_v36 (Il2CppClass<UnityEngine.Vector2>)+B8]");
							nint num6 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v947 @ rcx_v32 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
							num7 = 0f;
							((RectTransform)transform6).anchoredPosition = (Vector2)num4;
							if (oldContents == null)
							{
								Transform transform7 = base.transform;
								bool flag10 = (object)transform7 == null;
								num8 = num4;
								obj2 = 0;
								num2 = unchecked((nint)null);
								text = null;
								if (!flag10)
								{
									Transform transform8 = transform7.Find("XButton");
									if (!(transform8 != null))
									{
										goto IL_07f2;
									}
									bool flag11 = (object)transform8 == null;
									num8 = num4;
									obj2 = 0;
									num2 = unchecked((nint)null);
									text = null;
									if (!flag11)
									{
										int siblingIndex = transform8.GetSiblingIndex();
										siblingIndex2 = siblingIndex;
										goto IL_07e0;
									}
								}
							}
							else
							{
								bool flag12 = (object)oldContents == null;
								num8 = num4;
								obj2 = 0;
								num2 = unchecked((nint)null);
								text = null;
								if (!flag12)
								{
									Transform transform9 = oldContents.transform;
									bool flag13 = (object)transform9 == null;
									num8 = num4;
									obj2 = 0;
									num2 = unchecked((nint)null);
									text = null;
									if (!flag13)
									{
										int siblingIndex3 = transform9.GetSiblingIndex();
										siblingIndex2 = siblingIndex3 + 1;
										goto IL_07e0;
									}
								}
							}
						}
						else
						{
							Transform transform10 = base.transform;
							text = null;
						}
					}
				}
			}
			goto IL_06e5;
			IL_073a:
			return (RectTransform)(object)new IndexOutOfRangeException();
			IL_07e0:
			transform6.SetSiblingIndex(siblingIndex2);
			goto IL_07f2;
			IL_0720:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
			object obj3 = default;
			throw obj3;
			IL_06e5:
			ex = new NullReferenceException();
			goto IL_09c4;
			IL_09c4:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			goto IL_073a;
			IL_07f2:
			float num9 = default;
			float num10 = default;
			float num11 = default;
			float num12 = default;
			Text text2 = NewText("TitleSmall", (RectTransform)transform6, 1197f, num9, num10, num11, num12, 972f, 60, (Color)135f, (TextAnchor)700, (string)30f);
			Text text3 = NewText("TitleBig", (RectTransform)transform6, 1197f, num9, num10, num11, num12, 972f, 58, (Color)153f, (TextAnchor)700, (string)60f);
			bool flag14 = (object)text3 == null;
			float num13 = 1197f;
			num8 = 153f;
			num7 = 58f;
			obj2 = 0;
			num2 = (nint)transform6;
			text = "TitleBig";
			if (!flag14)
			{
				text3.fontStyle = FontStyle.Bold;
				Image image = NewImage("TitleLine", (RectTransform)transform6, 1197f, 972f, num9, num10, num11, num12, (Sprite)291f, (Color)186f);
				nint num14 = (nint)typeof(MeasureDatabasePage);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1115 @ rcx_v46 (Il2CppClass<WRMY.Lobby.MeasureDatabasePage>)+B8]");
				nint num15 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1116 @ rax_v57 (Il2CppStaticFields<WRMY.Lobby.MeasureDatabasePage>)+8]");
				num7 = 0f;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1116 @ rax_v57 (Il2CppStaticFields<WRMY.Lobby.MeasureDatabasePage>)+C]");
				num8 = 0f;
				RectTransform rectTransform = Place("Cards", (RectTransform)transform6, 1197f, 972f, num9, num10, num11, num12);
				bool flag15 = (object)rectTransform == null;
				float num16 = 1197f;
				num13 = 972f;
				obj2 = 0;
				num2 = unchecked((nint)null);
				text = (string)(object)transform6;
				if (!flag15)
				{
					GameObject gameObject2 = rectTransform.gameObject;
					bool flag16 = (object)gameObject2 == null;
					num16 = 1197f;
					num13 = 972f;
					obj2 = 0;
					num2 = unchecked((nint)null);
					text = null;
					if (!flag16)
					{
						RectMask2D rectMask2D = gameObject2.AddComponent<RectMask2D>();
						string[] array2 = new string[3];
						bool flag17 = array2 == null;
						num16 = 1197f;
						num13 = 972f;
						obj2 = 0;
						num2 = unchecked((nint)null);
						text = (string)3;
						if (!flag17)
						{
							if (array2.Length > 0)
							{
								array2[0] = "No.0418";
								if (array2.Length > 1)
								{
									array2[1] = "No.0419";
									if (array2.Length > 2)
									{
										array2[2] = "No.0420";
										Transform transform11 = null;
										while ((nint)transform11 < array2.Length)
										{
											object obj4 = (object)transform11 ^ (object)transform11;
											object obj5 = (object)transform11 & obj4;
											bool flag18 = (nint)obj5 < 0;
											bool flag19 = (nint)transform11 < 0;
											bool flag20 = (object)transform11 == null;
											bool flag21 = flag19 == flag18;
											bool flag22 = !flag20;
											bool locked = flag22 & flag21;
											CreateCard(rectTransform, array2[(object)transform11], locked, num9, num10);
											transform11 = (Transform)(transform11 + 1);
											if ((nint)transform11 >= 3)
											{
												return (RectTransform)transform6;
											}
										}
									}
								}
							}
							goto IL_073a;
						}
					}
				}
			}
			goto IL_06e5;
		}

		private void CreateCard(RectTransform clip, string number, bool locked, float x, float y)
		{
			//IL_000e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0013: Expected Obj, but got Unknown
			//IL_0385: Expected I, but got Obj
			//IL_0504: Expected F4, but got I
			//IL_0504: Expected F4, but got I
			//IL_00ba: Expected VT, but got I4
			//IL_011b: Expected VT, but got F4
			//IL_011b: Expected Obj, but got F4
			//IL_015e: Expected VT, but got F4
			//IL_015e: Expected Obj, but got F4
			//IL_01b7: Expected Obj, but got F4
			//IL_01b7: Expected I4, but got F4
			//IL_01b7: Expected VT, but got I4
			//IL_0203: Expected Obj, but got F4
			//IL_0203: Expected I4, but got F4
			//IL_0203: Expected VT, but got F4
			//IL_0203: Expected I4, but got F4
			//IL_03d9: Expected Obj, but got F4
			//IL_03d9: Expected I4, but got F4
			//IL_03d9: Expected VT, but got F4
			//IL_03d9: Expected I4, but got F4
			//IL_0262: Expected VT, but got F4
			//IL_0262: Expected Obj, but got F4
			//IL_02bb: Expected Obj, but got F4
			//IL_02bb: Expected I4, but got F4
			//IL_02bb: Expected VT, but got I4
			//IL_0425: Expected Obj, but got F4
			//IL_0425: Expected I4, but got F4
			//IL_0425: Expected VT, but got I4
			//IL_0425: Expected I4, but got F4
			//IL_030c: Expected VT, but got F4
			//IL_030c: Expected Obj, but got F4
			//IL_0365: Expected Obj, but got F4
			//IL_0365: Expected I4, but got F4
			//IL_0365: Expected VT, but got I4
			//IL_0471: Expected Obj, but got F4
			//IL_0471: Expected I4, but got F4
			//IL_0471: Expected VT, but got I4
			//IL_0471: Expected I4, but got F4
			//IL_0491: Expected Obj, but got F4
			//IL_0491: Expected I4, but got F4
			//IL_049f: Expected Obj, but got I4
			object obj2 = default;
			object obj = obj2 - 71;
			RectTransform rectTransform;
			float num4 = default;
			float num5 = default;
			float num6 = default;
			float num7 = default;
			Text text3 = default;
			RectTransform rectTransform4;
			do
			{
				nint num = (nint)typeof(MeasureDatabasePage);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v60 @ rcx_v3 (Il2CppClass<WRMY.Lobby.MeasureDatabasePage>)+B8]");
				nint num2 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ rax_v4 (Il2CppStaticFields<WRMY.Lobby.MeasureDatabasePage>)+8]");
				nint num3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v63 @ rax_v4 (Il2CppStaticFields<WRMY.Lobby.MeasureDatabasePage>)+C]");
				rectTransform = Place(number, clip, num3, 0f, num4, num5, num6, num7);
				if (locked)
				{
					GameObject gameObject = rectTransform.gameObject;
					CanvasGroup canvasGroup = gameObject.AddComponent<CanvasGroup>();
					canvasGroup.alpha = 0.5f;
					canvasGroup.blocksRaycasts = false;
					canvasGroup.interactable = false;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
				_ = 0;
				Image image = NewImage("Card", rectTransform, 1059f, 249f, num4, num5, num6, num7, null, (Color)0);
				if (locked)
				{
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
				_ = 0;
				Image image2 = NewImage("Photo", rectTransform, 1059f, 249f, num4, num5, num6, num7, (Sprite)20f, (Color)15f);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
				_ = 0;
				Image image3 = NewImage("Badge", rectTransform, 1059f, 249f, num4, num5, num6, num7, (Sprite)234f, (Color)20f);
				RectTransform rectTransform2 = image3.rectTransform;
				_ = Cream;
				Text text = NewText("Number", rectTransform2, 100f, num4, num5, num6, num7, 30f, 0, (Color)0, (TextAnchor)100, (string)30f);
				_ = Purple;
				Text text2 = NewText("NameLabel", rectTransform, 1059f, num4, num5, num6, num7, 249f, 242, (Color)64f, (TextAnchor)400, (string)30f);
				if (locked)
				{
					_ = Pink;
					text3 = NewText("Name", rectTransform, 1059f, num4, num5, num6, num7, 249f, 240, (Color)83f, (TextAnchor)440, (string)70f);
				}
				text3.fontStyle = FontStyle.Bold;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
				_ = 0;
				Image image4 = NewImage("Sex", rectTransform, 1059f, 249f, num4, num5, num6, num7, (Sprite)236f, (Color)166f);
				RectTransform rectTransform3 = image4.rectTransform;
				_ = Cream;
				Text text4 = NewText("Label", rectTransform3, 194f, num4, num5, num6, num7, 51f, 0, (Color)0, (TextAnchor)76, (string)51f);
				if (locked)
				{
					_ = Pink;
					Text text5 = NewText("Value", rectTransform3, 194f, num4, num5, num6, num7, 51f, 76, (Color)0, (TextAnchor)118, (string)51f);
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
				_ = 0;
				Image image5 = NewImage("Age", rectTransform, 1059f, 249f, num4, num5, num6, num7, (Sprite)448f, (Color)166f);
				rectTransform4 = image5.rectTransform;
				_ = Cream;
				Text text6 = NewText("Label", rectTransform4, 144f, num4, num5, num6, num7, 51f, 0, (Color)0, (TextAnchor)76, (string)51f);
			}
			while (!locked);
			_ = Pink;
			Text text7 = NewText("Value", rectTransform4, 144f, num4, num5, num6, num7, 51f, 76, (Color)0, (TextAnchor)68, (string)51f);
			CreateFile("Upper", rectTransform, 739f, (byte)(int)num4 != 0, (string)num5);
			object obj3 = (locked ? 1 : 0) ^ 1;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 641 Invalid \"Jump target not found in method: 0x180526160\"");
			throw new NullReferenceException();
		}

		private void CreateFile(string name, RectTransform card, float x, bool clickable, string sample)
		{
			//IL_004e: Expected VT, but got F4
			//IL_004e: Expected Obj, but got F4
			//IL_015d: Expected Obj, but got F4
			//IL_015d: Expected I4, but got F4
			//IL_015d: Expected VT, but got F4
			//IL_015d: Expected I4, but got F4
			float num = default;
			float num2 = default;
			float num3 = default;
			float num4 = default;
			Image image = NewImage(name, card, 1059f, 249f, num, num2, num3, num4, (Sprite)x, (Color)45f);
			object obj = default;
			if (obj != null)
			{
				image.raycastTarget = true;
				GameObject gameObject = image.gameObject;
				Button button = gameObject.AddComponent<Button>();
				button.transition = Selectable.Transition.None;
				GameObject gameObject2 = image.gameObject;
				PointerOver2 pointerOver = gameObject2.AddComponent<PointerOver2>();
				pointerOver.hoverScale = 1.05f;
			}
			string text = name + "Label";
			float num5 = x + 49f;
			float num6 = num5 - 72f;
			Text t = NewText(text, card, 1059f, num, num2, num3, num4, 249f, (int)num6, (Color)177f, (TextAnchor)144, (string)30f);
			FitOneLine fitOneLine = FitOneLine.Add(t, 12);
		}

		private static RectTransform Place(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h)
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00ab: Expected Obj, but got I
			//IL_00b3: Expected VT, but got Obj
			//IL_012c: Expected Obj, but got I4
			//IL_013c: Expected VT, but got Obj
			//IL_0177: Expected Obj, but got I4
			//IL_018d: Expected VT, but got Obj
			//IL_02a6: Expected Obj, but got I4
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
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v137 @ rdx_v19 (Il2CppClass<System.Type[]>)+40]");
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
					goto IL_02ca;
				}
				array[0] = typeFromHandle;
				GameObject gameObject = new GameObject(name, array);
				bool flag4 = (object)gameObject == null;
				Type[] array2 = array;
				object obj3 = 0;
				text = name;
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					bool flag5 = (object)transform == null;
					array2 = array;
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
						array2 = array;
						obj3 = 0;
						text2 = (string)(object)typeof(RectTransform);
						IndexOutOfRangeException ex = (IndexOutOfRangeException)(object)transform;
						if (!flag7)
						{
							transform2.SetParent(parent, worldPositionStays: false);
							Vector2 vector = default;
							((RectTransform)transform2).anchorMax = vector;
							((RectTransform)transform2).anchorMin = vector;
							((RectTransform)transform2).pivot = vector;
							((RectTransform)transform2).sizeDelta = vector;
							((RectTransform)transform2).anchoredPosition = vector;
							return (RectTransform)transform2;
						}
						goto IL_02ca;
					}
				}
			}
			throw new NullReferenceException();
			IL_02ca:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			RectTransform result = default;
			return result;
		}

		private unsafe static Image NewImage(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h, Sprite sprite, Color color)
		{
			//IL_00ba: Expected VT, but got Ref
			//IL_01ca: Expected VT, but got Ref
			float x2 = default;
			float y2 = default;
			float w2 = default;
			float h2 = default;
			RectTransform rectTransform = Place(name, parent, pw, ph, x2, y2, w2, h2);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Image image = gameObject.AddComponent<Image>();
					if ((object)image != null)
					{
						Sprite sprite2 = default;
						image.sprite = sprite2;
						object obj = default;
						image.color = (Color)(&obj);
						image.raycastTarget = false;
						if (sprite2 == null)
						{
							object obj2 = default;
							float num = (float)obj2 - 1f;
							float num2 = (float)obj2 - 1f;
							object obj3 = default;
							float num3 = (float)obj3 - 1f;
							float num4 = (float)obj2 - 1f;
							float num5 = num * num;
							float num6 = num3 * num3;
							float num7 = num2 * num2;
							float num8 = num5 + num6;
							float num9 = num4 * num4;
							float num10 = num8 + num7;
							float num11 = num10 + num9;
							if (9.9999994E-11f > num11)
							{
								image.color = (Color)(&obj);
							}
						}
						return image;
					}
				}
			}
			return (Image)(object)new NullReferenceException();
		}

		private unsafe Text NewText(string name, RectTransform parent, float pw, float ph, float x, float y, float w, float h, int size, Color color, TextAnchor align, string sample)
		{
			//IL_002a: Expected F4, but got I4
			//IL_00cd: Expected VT, but got Ref
			float x2 = default;
			float y2 = default;
			float w2 = default;
			float h2 = default;
			RectTransform rectTransform = Place(name, parent, pw, size, x2, y2, w2, h2);
			if ((object)rectTransform != null)
			{
				GameObject gameObject = rectTransform.gameObject;
				if ((object)gameObject != null)
				{
					Text text = gameObject.AddComponent<Text>();
					if ((object)text != null)
					{
						text.font = _font;
						int fontSize = default;
						text.fontSize = fontSize;
						object obj = default;
						text.color = (Color)(&obj);
						TextAnchor alignment = default;
						text.alignment = alignment;
						text.horizontalOverflow = HorizontalWrapMode.Overflow;
						text.verticalOverflow = VerticalWrapMode.Overflow;
						text.supportRichText = false;
						text.raycastTarget = false;
						string text2 = default;
						text.text = text2;
						return text;
					}
				}
			}
			return (Text)(object)new NullReferenceException();
		}

		public MeasureDatabasePage()
		{
			Card[] cards = new Card[0];
			_cards = cards;
			Dictionary<Graphic, Color> dictionary = new Dictionary<Graphic, Color>();
			_baseColors = dictionary;
		}

		static MeasureDatabasePage()
		{
			//IL_0016: Expected VT, but got I
			//IL_0024: Expected I, but got Obj
			//IL_003e: Expected VT, but got I4
			//IL_0079: Expected VT, but got I
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45960]");
			ClipRect = (Rect)0;
			nint num = (nint)typeof(MeasureDatabasePage);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v30 @ rax_v3 (Il2CppClass<WRMY.Lobby.MeasureDatabasePage>)+B8]");
			nint num2 = 0;
			FirstCard = (Vector2)1113587712;
			_ = 1130561536;
			Color color = default;
			Navy = color;
			Purple = color;
			Pink = color;
			Cream = color;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F456B0]");
			LockedTint = (Color)0;
		}
	}
}

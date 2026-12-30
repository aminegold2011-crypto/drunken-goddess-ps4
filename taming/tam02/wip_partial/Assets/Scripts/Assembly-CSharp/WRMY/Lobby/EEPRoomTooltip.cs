using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class EEPRoomTooltip : MonoBehaviour
	{
		private struct Room
		{
			public string key;

			public Rect px;

			public Room(string key, float x0, float y0, float x1, float y1)
			{
				this.key = key;
				Rect rect = default;
				px = rect;
			}
		}

		private const string PlanSprite = "EEP_Map";

		private const float ImageW = 1920f;

		private const float ImageH = 1080f;

		private static readonly Room[] Rooms;

		private static readonly Color HighlightColor;

		private static readonly Color TipBg;

		private static readonly Color TipText;

		private const int FontSize = 28;

		private const float PadX = 18f;

		private const float PadY = 10f;

		private static readonly Vector2 CursorOffset;

		private RectTransform _rt;

		private RectTransform _tip;

		private RectTransform _highlight;

		private Text _text;

		private Canvas _canvas;

		private int _current = -1;

		private int _lang;

		private static Sprite _rounded;

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
		private static void Boot()
		{
			UnityAction<Scene, LoadSceneMode> value = (UnityAction<Scene, LoadSceneMode>)(object)new UnityAction<Scene, System.Int32Enum>(OnSceneLoaded);
			SceneManager.sceneLoaded -= value;
			UnityAction<Scene, LoadSceneMode> value2 = (UnityAction<Scene, LoadSceneMode>)(object)new UnityAction<Scene, System.Int32Enum>(OnSceneLoaded);
			SceneManager.sceneLoaded += value2;
			Scene activeScene = SceneManager.GetActiveScene();
			Attach(activeScene);
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			Attach(scene);
		}

		private static void Attach(Scene scene)
		{
			//IL_003d: Expected Obj, but got I4
			//IL_0046: Expected Obj, but got I4
			//IL_004f: Expected Obj, but got I4
			//IL_023c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0241: Expected Obj, but got Unknown
			//IL_016d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0172: Expected Obj, but got Unknown
			Scene scene2 = default;
			if (!scene2.IsValid() || !scene2.isLoaded)
			{
				return;
			}
			Image[] array = Resources.FindObjectsOfTypeAll<Image>();
			object obj = 0;
			object obj2 = 0;
			object obj3 = 0;
			object obj4 = default;
			while ((nint)obj3 < array.Length)
			{
				Image image = array[obj];
				if (array[obj] != null)
				{
					GameObject gameObject = array[obj].gameObject;
					Scene scene3 = gameObject.scene;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181BBCFA0");
					if (obj4 == null && image.sprite != null)
					{
						string text = image.sprite.name;
						if (text == "EEP_Map")
						{
							obj2++;
							EEPRoomTooltip component = array[obj].GetComponent<EEPRoomTooltip>();
							if (component == null)
							{
								GameObject gameObject2 = array[obj].gameObject;
								EEPRoomTooltip eEPRoomTooltip = gameObject2.AddComponent<EEPRoomTooltip>();
							}
							Transform t = array[obj].transform;
							string text2 = PathOf(t);
							string message = "[EEP] Room tooltips on " + text2;
							Debug.Log(message);
						}
					}
				}
				obj++;
				obj3 = obj;
			}
			if (obj2 == null)
			{
				string text3 = scene2.name;
				if (text3 == "Lobby")
				{
					Debug.LogWarning("[EEP] No Image showing EEP_Map in the Lobby scene; room tooltips are off.");
				}
			}
		}

		private static string PathOf(Transform t)
		{
			if ((object)t != null)
			{
				string text = t.name;
				Transform transform = t;
				while (true)
				{
					Transform parent = transform.parent;
					if (parent != null)
					{
						if ((object)parent == null)
						{
							break;
						}
						string text2 = parent.name;
						text = text2 + "/" + text;
						transform = parent;
						continue;
					}
					return text;
				}
			}
			return (string)(object)new NullReferenceException();
		}

		private void Awake()
		{
			//IL_00c6: Expected I4, but got I8
			Transform transform = base.transform;
			if ((object)transform == null)
			{
				_rt = null;
				goto IL_0093;
			}
			bool flag = (object)transform.GetType() != typeof(RectTransform);
			Transform transform2 = null;
			if (!flag)
			{
				transform2 = transform;
			}
			if ((object)transform2 != null)
			{
				_rt = (RectTransform)transform2;
				bool flag2 = (object)transform.GetType() != typeof(RectTransform);
				Transform transform3 = null;
				if (!flag2)
				{
					transform3 = transform;
				}
				bool flag3 = (object)transform3 == null;
				Transform transform4 = transform;
				Transform typeFromHandle = (Transform)(object)typeof(RectTransform);
				if (!flag3)
				{
					goto IL_0093;
				}
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				Transform typeFromHandle = transform;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			return;
			IL_0093:
			Canvas componentInParent = GetComponentInParent<Canvas>();
			_canvas = componentInParent;
			Build();
			Show(-1);
		}

		private void OnDisable()
		{
			//IL_000f: Expected I4, but got I8
			Show(-1);
		}

		private void Update()
		{
			//IL_00b3: Expected I4, but got I8
			//IL_00f1: Expected Obj, but got VT
			//IL_0125: Unknown result type (might be due to invalid IL or missing references)
			//IL_012a: Expected Obj, but got Unknown
			//IL_0160: Expected I4, but got I8
			//IL_0181: Expected Obj, but got I4
			//IL_0189: Unknown result type (might be due to invalid IL or missing references)
			//IL_018e: Expected Obj, but got Unknown
			//IL_019e: Invalid comparison between F4 and I
			//IL_01cf: Expected VT, but got I
			//IL_01d7: Invalid comparison between VT and F4
			//IL_01fe: Invalid comparison between F4 and I
			//IL_022f: Expected VT, but got I
			//IL_0237: Invalid comparison between VT and F4
			//IL_027f: Expected Obj, but got I4
			Camera cam;
			if (_canvas != null && _canvas.renderMode != RenderMode.ScreenSpaceOverlay)
			{
				Camera worldCamera = _canvas.worldCamera;
				cam = worldCamera;
			}
			else
			{
				cam = null;
			}
			Vector3 mousePosition = Input.mousePosition;
			Vector2 vector = default;
			bool flag = RectTransformUtility.ScreenPointToLocalPointInRectangle(_rt, vector, cam, out var localPoint);
			bool flag2 = !flag;
			int num = -1;
			if (!flag2)
			{
				Rect rect = _rt.rect;
				float num2 = (float)localPoint - rect.xMin;
				object obj = vector + vector;
				float num3 = num2 / (float)vector;
				object obj3 = default;
				object obj2 = obj - obj3;
				float num4 = num3 * 1920f;
				object obj4 = obj2 / vector;
				float num5 = (float)obj4 * 1080f;
				Vector2 vector2 = vector;
				int num6 = 0;
				while (true)
				{
					Room[] rooms = Rooms;
					bool flag3 = num6 >= rooms.Length;
					num = -1;
					if (flag3)
					{
						break;
					}
					Room[] rooms2 = Rooms;
					object obj5 = num6 * 2;
					object obj6 = num6 + obj5;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rcx_v25 (Room[])+28+v432 @ r8_v11*8]");
					if (!(num4 < 0f))
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rcx_v25 (Room[])+30+v432 @ r8_v11*8]");
						nint num7 = 0;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rcx_v25 (Room[])+28+v432 @ r8_v11*8]");
						vector2 = (Vector2)(num7 + 0);
						if (vector2 > (object)num4)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rcx_v25 (Room[])+2C+v432 @ r8_v11*8]");
							if (!(num5 < 0f))
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rcx_v25 (Room[])+34+v432 @ r8_v11*8]");
								nint num8 = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v200 @ rcx_v25 (Room[])+2C+v432 @ r8_v11*8]");
								vector2 = (Vector2)(num8 + 0);
								bool flag4 = vector2 < (object)num5;
								float num9 = (float)vector2 - num5;
								bool flag5 = num9 == 0f;
								bool flag6 = !flag4;
								bool flag7 = !flag5;
								object obj7 = flag7 & flag6;
								if (obj7 != null)
								{
									num = num6;
									break;
								}
							}
						}
					}
					num6++;
				}
			}
			if (num == _current)
			{
				if (num < 0)
				{
					return;
				}
				int language = UIText.Language;
				if (language == _lang)
				{
					goto IL_032a;
				}
			}
			Show(num);
			if (num >= 0)
			{
				goto IL_032a;
			}
			return;
			IL_032a:
			PlaceTip(localPoint);
		}

		private Vector2 ToImagePx(Vector2 local)
		{
			//IL_0041: Expected VT, but got Obj
			if ((object)_rt != null)
			{
				Rect rect = _rt.rect;
				Vector2 result = default;
				return result;
			}
			NullReferenceException ex = new NullReferenceException();
			return (Vector2)ex;
		}

		private static int RoomAt(Vector2 px)
		{
			//IL_0197: Expected I4, but got I8
			//IL_01c2: Expected I4, but got Obj
			//IL_005a: Expected Obj, but got I4
			//IL_0062: Unknown result type (might be due to invalid IL or missing references)
			//IL_0067: Expected Obj, but got Unknown
			//IL_0077: Invalid comparison between VT and I
			//IL_00a8: Expected Obj, but got I
			//IL_00b0: Invalid comparison between Obj and VT
			//IL_0108: Expected Obj, but got I
			//IL_0155: Expected Obj, but got I4
			int num = 0;
			object obj4 = default;
			while (true)
			{
				Room[] rooms = Rooms;
				if (num >= rooms.Length)
				{
					return -1;
				}
				Room[] rooms2 = Rooms;
				if (num >= rooms2.Length)
				{
					break;
				}
				object obj = num * 2;
				object obj2 = num + obj;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rcx_v8 (Room[])+28+v41 @ r8_v2*8]");
				if (px >= (object)0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rcx_v8 (Room[])+30+v41 @ r8_v2*8]");
					nint num2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rcx_v8 (Room[])+28+v41 @ r8_v2*8]");
					object obj3 = num2 + 0;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) > System.Runtime.CompilerServices.Unsafe.As<Vector2, UIntPtr>(ref px))
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rcx_v8 (Room[])+2C+v41 @ r8_v2*8]");
						if ((nint)obj4 >= 0)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rcx_v8 (Room[])+34+v41 @ r8_v2*8]");
							nint num3 = 0;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v47 @ rcx_v8 (Room[])+2C+v41 @ r8_v2*8]");
							obj3 = num3 + 0;
							bool flag = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4);
							object obj5 = obj3 - obj4;
							bool flag2 = obj5 == null;
							bool flag3 = !flag;
							bool flag4 = !flag2;
							object obj6 = flag4 & flag3;
							if (obj6 != null)
							{
								return num;
							}
						}
					}
				}
				num++;
			}
			IndexOutOfRangeException ex = new IndexOutOfRangeException();
			return (int)ex;
		}

		private unsafe void Show(int room)
		{
			//IL_0183: Expected Obj, but got Ref
			_current = room;
			int num = room >> 31;
			int num2 = num ^ 1;
			if (_tip != null)
			{
				GameObject gameObject = _tip.gameObject;
				gameObject.SetActive((byte)num2 != 0);
			}
			if (_highlight != null)
			{
				GameObject gameObject2 = _highlight.gameObject;
				gameObject2.SetActive((byte)num2 != 0);
			}
			if (num2 != 0)
			{
				int language = UIText.Language;
				_lang = language;
				UnityEngine.Object obj;
				if (DataManager.instance != null)
				{
					Font currentFont = DataManager.instance.GetCurrentFont();
					obj = currentFont;
				}
				else
				{
					obj = null;
				}
				if (obj != null)
				{
					_text.font = (Font)obj;
				}
				Room[] rooms = Rooms;
				string text = UIText.Get((string)System.Runtime.CompilerServices.Unsafe.AsPointer(ref rooms[room]));
				_text.text = text;
				float preferredWidth = _text.preferredWidth;
				float preferredHeight = _text.preferredHeight;
				Vector2 vector = default;
				_tip.sizeDelta = vector;
				Rect rect = _rt.rect;
				_highlight.anchoredPosition = vector;
				_highlight.sizeDelta = vector;
				_tip.SetAsLastSibling();
			}
		}

		private void PlaceTip(Vector2 local)
		{
			//IL_0036: Expected I, but got Obj
			//IL_00bb: Expected Obj, but got VT
			//IL_00cb: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d0: Expected Obj, but got Unknown
			//IL_00d8: Unknown result type (might be due to invalid IL or missing references)
			//IL_00dd: Expected Obj, but got Unknown
			//IL_00f9: Invalid comparison between Obj and F4
			//IL_01b2: Invalid comparison between VT and Obj
			//IL_01f9: Invalid comparison between F4 and Obj
			//IL_016f: Unknown result type (might be due to invalid IL or missing references)
			//IL_0174: Expected Obj, but got Unknown
			//IL_0181: Expected Obj, but got VT
			//IL_011e: Expected Obj, but got VT
			//IL_0126: Unknown result type (might be due to invalid IL or missing references)
			//IL_012b: Expected Obj, but got Unknown
			//IL_004d: Invalid comparison between Obj and F4
			//IL_0150: Unknown result type (might be due to invalid IL or missing references)
			//IL_0155: Expected Obj, but got Unknown
			Rect rect = _rt.rect;
			Vector2 sizeDelta = _tip.sizeDelta;
			nint num = (nint)typeof(EEPRoomTooltip);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v299 @ rcx_v10 (Il2CppClass<WRMY.Lobby.EEPRoomTooltip>)+B8]");
			nint num2 = 0;
			object obj = local + CursorOffset;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v193 @ rax_v7 (Il2CppStaticFields<WRMY.Lobby.EEPRoomTooltip>)+3C]");
			object obj3 = default;
			object obj2 = obj3 + 0;
			object obj4 = sizeDelta + obj;
			Vector2 vector = default;
			float num3 = rect.xMin + (float)vector;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj4) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num3))
			{
				object obj5 = local - CursorOffset;
				obj = obj5 - sizeDelta;
			}
			object obj7 = default;
			object obj6 = obj2 - obj7;
			if (vector > obj6)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v299 @ rcx_v10 (Il2CppClass<WRMY.Lobby.EEPRoomTooltip>)+B8]");
				nint num4 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v297 @ rax_v12 (Il2CppStaticFields<WRMY.Lobby.EEPRoomTooltip>)+3C]");
				object obj8 = obj3 - 0;
				obj2 = obj8 + obj7;
			}
			float num5 = rect.xMin + (float)vector;
			float num6 = num5 - (float)sizeDelta;
			float xMin = rect.xMin;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)xMin) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) || System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num6))
			{
			}
			object obj9 = obj7 + vector;
			object obj10 = vector + vector;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj9) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) || System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj10))
			{
			}
			_tip.anchoredPosition = vector;
		}

		private unsafe void Build()
		{
			//IL_0014: Expected VT, but got Obj
			//IL_003a: Expected VT, but got Obj
			//IL_00cd: Expected VT, but got Obj
			//IL_006d: Expected I, but got Obj
			//IL_007d: Expected Obj, but got I
			//IL_009e: Expected VT, but got Obj
			//IL_0184: Expected Obj, but got I4
			//IL_0195: Expected VT, but got Obj
			//IL_00fb: Expected I, but got Obj
			//IL_010b: Expected Obj, but got I
			//IL_0d83: Expected Obj, but got I4
			//IL_0d91: Expected I, but got Obj
			//IL_0285: Expected Obj, but got I4
			//IL_028f: Expected VT, but got Obj
			//IL_0dbf: Expected Obj, but got I4
			//IL_1002: Expected I, but got Obj
			//IL_02d7: Expected Obj, but got I4
			//IL_02ef: Expected VT, but got Obj
			//IL_0366: Expected Obj, but got I4
			//IL_036c: Expected Obj, but got I
			//IL_037a: Expected VT, but got Obj
			//IL_0390: Expected I, but got Obj
			//IL_03a9: Expected Obj, but got I
			//IL_03b6: Expected VT, but got Ref
			//IL_03be: Expected I, but got Obj
			//IL_03ce: Expected Obj, but got I
			//IL_03f9: Expected VT, but got Obj
			//IL_0424: Expected VT, but got Obj
			//IL_04b7: Expected VT, but got Obj
			//IL_0457: Expected I, but got Obj
			//IL_0467: Expected Obj, but got I
			//IL_056e: Expected Obj, but got I4
			//IL_057f: Expected VT, but got Obj
			//IL_04e5: Expected I, but got Obj
			//IL_04f5: Expected Obj, but got I
			//IL_0e47: Expected Obj, but got I4
			//IL_066f: Expected Obj, but got I4
			//IL_0679: Expected VT, but got Obj
			//IL_0e83: Expected Obj, but got I4
			//IL_06bc: Expected Obj, but got I4
			//IL_06d0: Expected VT, but got Obj
			//IL_0750: Expected Obj, but got I4
			//IL_0756: Expected Obj, but got I
			//IL_075f: Expected VT, but got I4
			//IL_07a3: Expected VT, but got Ref
			//IL_07ab: Expected I, but got Obj
			//IL_07bb: Expected Obj, but got I
			//IL_07e6: Expected VT, but got Obj
			//IL_0807: Expected Obj, but got I4
			//IL_081a: Expected VT, but got Obj
			//IL_08b6: Expected VT, but got Obj
			//IL_084d: Expected I, but got Obj
			//IL_085d: Expected Obj, but got I
			//IL_087f: Expected Obj, but got I4
			//IL_0976: Expected Obj, but got I4
			//IL_0987: Expected VT, but got Obj
			//IL_08e4: Expected I, but got Obj
			//IL_08f4: Expected Obj, but got I
			//IL_0916: Expected Obj, but got I4
			//IL_09c2: Expected Obj, but got I4
			//IL_09d8: Expected VT, but got Obj
			//IL_0f07: Expected Obj, but got I4
			//IL_0f15: Expected I, but got Obj
			//IL_0f67: Expected I, but got Obj
			//IL_0a62: Expected Obj, but got I4
			//IL_0a74: Expected VT, but got Obj
			//IL_0aa0: Expected I, but got Obj
			//IL_0aaa: Expected VT, but got Obj
			//IL_0ad2: Expected Obj, but got I4
			//IL_0ae2: Expected Obj, but got I
			//IL_0b16: Expected Obj, but got I
			//IL_0b3a: Expected Obj, but got I4
			//IL_0b42: Expected Obj, but got Ref
			//IL_0b4c: Expected VT, but got Obj
			//IL_0b89: Expected Obj, but got I4
			//IL_0b92: Expected Obj, but got I4
			//IL_0b9c: Expected VT, but got Obj
			//IL_0bd9: Expected Obj, but got I4
			//IL_0be2: Expected Obj, but got I4
			//IL_0bec: Expected VT, but got Obj
			//IL_0c14: Expected VT, but got Obj
			//IL_0c33: Expected Obj, but got I4
			//IL_0c3c: Expected Obj, but got I4
			//IL_0fc3: Expected Obj, but got I4
			//IL_0fd1: Expected VT, but got Obj
			//IL_0cc0: Expected Obj, but got I4
			//IL_0cce: Expected VT, but got Obj
			Type[] array = new Type[2];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			RuntimeTypeHandle runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
			Transform transform3;
			Transform transform4;
			Transform transform6;
			Transform typeFromHandle5;
			nint num3;
			if (!flag)
			{
				if ((object)typeFromHandle != null)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v459 @ rdx_v108 (Il2CppClass<System.Type[]>)+40]");
					text = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag2 = obj == null;
					runtimeTypeHandle = (RuntimeTypeHandle)typeFromHandle;
					if (flag2)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type = default;
						throw type;
					}
				}
				array[0] = typeFromHandle;
				Type typeFromHandle2 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
				if ((object)typeFromHandle2 != null)
				{
					nint num2 = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v735 @ rdx_v106 (Il2CppClass<System.Type[]>)+40]");
					object obj2 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj3 = default;
					bool flag3 = obj3 == null;
					Type type2 = typeFromHandle2;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type3 = default;
						throw type3;
					}
				}
				array[1] = typeFromHandle2;
				GameObject gameObject = new GameObject("RoomHighlight", array);
				bool flag4 = (object)gameObject == null;
				Type[] array2 = array;
				object obj4 = 0;
				text = "RoomHighlight";
				runtimeTypeHandle = (RuntimeTypeHandle)gameObject;
				if (!flag4)
				{
					Transform transform = gameObject.transform;
					if ((object)transform == null)
					{
						_highlight = null;
						text = null;
					}
					else
					{
						bool flag5 = (object)transform.GetType() != typeof(RectTransform);
						Transform transform2 = null;
						if (!flag5)
						{
							transform2 = transform;
						}
						bool flag6 = (object)transform2 == null;
						array2 = array;
						obj4 = 0;
						num3 = (nint)typeof(RectTransform);
						if (flag6)
						{
							goto IL_0fdf;
						}
						_highlight = (RectTransform)transform2;
						bool flag7 = (object)transform.GetType() != typeof(RectTransform);
						text = null;
						if (!flag7)
						{
							text = (string)(object)transform;
						}
						bool flag8 = text == null;
						array2 = array;
						obj4 = 0;
						transform3 = (Transform)(object)typeof(RectTransform);
						if (flag8)
						{
							goto IL_0fef;
						}
					}
					bool flag9 = (object)_highlight == null;
					array2 = array;
					obj4 = 0;
					runtimeTypeHandle = (RuntimeTypeHandle)_highlight;
					if (!flag9)
					{
						_highlight.SetParent(_rt, worldPositionStays: false);
						bool flag10 = (object)_highlight == null;
						array2 = null;
						obj4 = 0;
						text = (string)(object)_rt;
						runtimeTypeHandle = (RuntimeTypeHandle)typeof(EEPRoomTooltip);
						if (!flag10)
						{
							Vector2 vector = default;
							_highlight.anchorMax = vector;
							_highlight.anchorMin = vector;
							_highlight.pivot = vector;
							Image component = gameObject.GetComponent<Image>();
							bool flag11 = (object)component == null;
							Vector2 vector2 = vector;
							array2 = null;
							obj4 = 0;
							text = (string)0;
							runtimeTypeHandle = (RuntimeTypeHandle)typeof(EEPRoomTooltip);
							if (!flag11)
							{
								nint num4 = (nint)component;
								vector2 = (Vector2)HighlightColor;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1253 @ r8_v19 (Il2CppClass<UnityEngine.UI.Image>)+2A8]");
								obj4 = 0;
								Vector2 vector3 = default;
								component.color = (Color)(&vector3);
								nint num5 = (nint)component;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1258 @ r8_v21 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
								array2 = (Type[])0;
								component.raycastTarget = false;
								Type[] array3 = new Type[2];
								Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
								bool flag12 = array3 == null;
								text = null;
								runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
								if (!flag12)
								{
									if ((object)typeFromHandle3 != null)
									{
										nint num6 = (nint)array3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1291 @ rdx_v100 (Il2CppClass<System.Type[]>)+40]");
										object obj5 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj6 = default;
										bool flag13 = obj6 == null;
										Type type4 = typeFromHandle3;
										if (flag13)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											Type type5 = default;
											throw type5;
										}
									}
									array3[0] = typeFromHandle3;
									Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
									if ((object)typeFromHandle4 != null)
									{
										nint num7 = (nint)array3;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1319 @ rdx_v98 (Il2CppClass<System.Type[]>)+40]");
										object obj7 = 0;
										Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
										object obj8 = default;
										bool flag14 = obj8 == null;
										Type type6 = typeFromHandle4;
										if (flag14)
										{
											Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
											Type type7 = default;
											throw type7;
										}
									}
									array3[1] = typeFromHandle4;
									GameObject gameObject2 = new GameObject("RoomTooltip", array3);
									bool flag15 = (object)gameObject2 == null;
									array2 = array3;
									obj4 = 0;
									text = "RoomTooltip";
									runtimeTypeHandle = (RuntimeTypeHandle)gameObject2;
									if (!flag15)
									{
										transform4 = gameObject2.transform;
										if ((object)transform4 == null)
										{
											_tip = null;
											text = null;
										}
										else
										{
											bool flag16 = (object)transform4.GetType() != typeof(RectTransform);
											Transform transform5 = null;
											if (!flag16)
											{
												transform5 = transform4;
											}
											bool flag17 = (object)transform5 == null;
											array2 = array3;
											obj4 = 0;
											typeFromHandle5 = (Transform)(object)typeof(RectTransform);
											if (flag17)
											{
												goto IL_1007;
											}
											_tip = (RectTransform)transform5;
											bool flag18 = (object)transform4.GetType() != typeof(RectTransform);
											text = null;
											if (!flag18)
											{
												text = (string)(object)transform4;
											}
											bool flag19 = text == null;
											array2 = array3;
											obj4 = 0;
											transform6 = (Transform)(object)typeof(RectTransform);
											if (flag19)
											{
												goto IL_101f;
											}
										}
										bool flag20 = (object)_tip == null;
										array2 = array3;
										obj4 = 0;
										runtimeTypeHandle = (RuntimeTypeHandle)_tip;
										if (!flag20)
										{
											_tip.SetParent(_rt, worldPositionStays: false);
											bool flag21 = (object)_tip == null;
											array2 = null;
											obj4 = 0;
											text = (string)(object)_rt;
											runtimeTypeHandle = (RuntimeTypeHandle)_tip;
											if (!flag21)
											{
												_tip.anchorMax = vector;
												_tip.anchorMin = vector;
												_tip.pivot = vector;
												Image component2 = gameObject2.GetComponent<Image>();
												Sprite sprite = RoundedSprite();
												bool flag22 = (object)component2 == null;
												vector2 = vector;
												array2 = null;
												obj4 = 0;
												text = (string)0;
												runtimeTypeHandle = (RuntimeTypeHandle)0;
												if (!flag22)
												{
													component2.sprite = sprite;
													component2.type = Image.Type.Sliced;
													vector2 = (Vector2)TipBg;
													component2.color = (Color)(&vector3);
													nint num8 = (nint)component2;
													Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1416 @ r8_v32 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
													array2 = (Type[])0;
													component2.raycastTarget = false;
													Type[] array4 = new Type[2];
													Type typeFromHandle6 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
													bool flag23 = array4 == null;
													obj4 = 0;
													text = null;
													runtimeTypeHandle = (RuntimeTypeHandle)typeof(RectTransform);
													if (!flag23)
													{
														if ((object)typeFromHandle6 != null)
														{
															nint num9 = (nint)array4;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1434 @ rdx_v92 (Il2CppClass<System.Type[]>)+40]");
															object obj9 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
															object obj10 = default;
															bool flag24 = obj10 == null;
															obj4 = 0;
															Type type8 = typeFromHandle6;
															if (flag24)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																Type type9 = default;
																throw type9;
															}
														}
														array4[0] = typeFromHandle6;
														Type typeFromHandle7 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Text));
														if ((object)typeFromHandle7 != null)
														{
															nint num10 = (nint)array4;
															Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1462 @ rdx_v90 (Il2CppClass<System.Type[]>)+40]");
															object obj11 = 0;
															Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
															object obj12 = default;
															bool flag25 = obj12 == null;
															obj4 = 0;
															Type type10 = typeFromHandle7;
															if (flag25)
															{
																Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
																object obj13 = default;
																throw obj13;
															}
														}
														array4[1] = typeFromHandle7;
														GameObject gameObject3 = new GameObject("Text", array4);
														bool flag26 = (object)gameObject3 == null;
														array2 = array4;
														obj4 = 0;
														text = "Text";
														runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
														if (!flag26)
														{
															Transform transform7 = gameObject3.transform;
															bool flag27 = (object)transform7 == null;
															array2 = array4;
															obj4 = 0;
															text = (string)(object)typeof(RectTransform);
															runtimeTypeHandle = (RuntimeTypeHandle)gameObject3;
															if (!flag27)
															{
																bool flag28 = (object)transform7.GetType() != typeof(RectTransform);
																Transform transform8 = null;
																if (!flag28)
																{
																	transform8 = transform7;
																}
																bool flag29 = (object)transform8 == null;
																array2 = array4;
																obj4 = 0;
																nint num11 = (nint)typeof(RectTransform);
																if (flag29)
																{
																	Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
																	transform6 = transform7;
																	goto IL_101f;
																}
																transform8.SetParent(_tip, worldPositionStays: false);
																((RectTransform)transform8).anchorMin = vector;
																((RectTransform)transform8).anchorMax = vector;
																((RectTransform)transform8).offsetMin = vector;
																nint num12 = (nint)typeof(Vector2);
																Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1595 @ rax_v101 (Il2CppClass<UnityEngine.Vector2>)+B8]");
																nint num13 = 0;
																((RectTransform)transform8).offsetMax = vector;
																Text text2 = (_text = gameObject3.GetComponent<Text>());
																bool flag30 = (object)_text == null;
																vector2 = vector;
																array2 = null;
																obj4 = 0;
																text = (string)(object)text2;
																runtimeTypeHandle = (RuntimeTypeHandle)_text;
																if (!flag30)
																{
																	_text.fontSize = 28;
																	nint num14 = (nint)typeof(EEPRoomTooltip);
																	runtimeTypeHandle = (RuntimeTypeHandle)_text;
																	bool flag31 = (object)_text == null;
																	vector2 = vector;
																	array2 = null;
																	obj4 = 0;
																	Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v211 @ rax_v106 (Il2CppClass<WRMY.Lobby.EEPRoomTooltip>)+B8]");
																	text = (string)0;
																	if (!flag31)
																	{
																		IntPtr value = runtimeTypeHandle.value;
																		vector2 = (Vector2)TipText;
																		Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1605 @ r8_v41 (System.IntPtr)+2B0]");
																		array2 = (Type[])0;
																		Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1605 @ r8_v41 (System.IntPtr)+2A8] (should have been resolved before IL gen)");
																		bool flag32 = (object)_text == null;
																		obj4 = 0;
																		text = (string)(&vector3);
																		runtimeTypeHandle = (RuntimeTypeHandle)_text;
																		if (!flag32)
																		{
																			_text.alignment = TextAnchor.MiddleCenter;
																			bool flag33 = (object)_text == null;
																			array2 = null;
																			obj4 = 0;
																			text = (string)4;
																			runtimeTypeHandle = (RuntimeTypeHandle)_text;
																			if (!flag33)
																			{
																				_text.horizontalOverflow = HorizontalWrapMode.Overflow;
																				bool flag34 = (object)_text == null;
																				array2 = null;
																				obj4 = 0;
																				text = (string)1;
																				runtimeTypeHandle = (RuntimeTypeHandle)_text;
																				if (!flag34)
																				{
																					_text.verticalOverflow = VerticalWrapMode.Overflow;
																					runtimeTypeHandle = (RuntimeTypeHandle)_text;
																					bool flag35 = (object)_text == null;
																					array2 = null;
																					obj4 = 0;
																					text = (string)1;
																					if (!flag35)
																					{
																						IntPtr value2 = runtimeTypeHandle.value;
																						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v1607 @ r8_v46 (System.IntPtr)+2C8] (should have been resolved before IL gen)");
																						if (!(DataManager.instance != null))
																						{
																							return;
																						}
																						bool flag36 = (object)DataManager.instance == null;
																						array2 = null;
																						obj4 = 0;
																						text = null;
																						runtimeTypeHandle = (RuntimeTypeHandle)DataManager.instance;
																						if (!flag36)
																						{
																							Font currentFont = DataManager.instance.GetCurrentFont();
																							bool flag37 = (object)_text == null;
																							array2 = null;
																							obj4 = 0;
																							text = null;
																							runtimeTypeHandle = (RuntimeTypeHandle)DataManager.instance;
																							if (!flag37)
																							{
																								_text.font = currentFont;
																								return;
																							}
																						}
																					}
																				}
																			}
																		}
																	}
																}
															}
														}
													}
												}
											}
										}
									}
								}
							}
						}
					}
				}
			}
			throw new NullReferenceException();
			IL_1007:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			transform3 = transform4;
			goto IL_0fef;
			IL_101f:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			typeFromHandle5 = transform6;
			goto IL_1007;
			IL_0fef:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			num3 = (nint)transform3;
			goto IL_0fdf;
			IL_0fdf:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			throw new IndexOutOfRangeException();
		}

		private static void Pin(RectTransform rt)
		{
			Vector2 vector = default;
			rt.anchorMax = vector;
			rt.anchorMin = vector;
			rt.pivot = vector;
		}

		private unsafe static Sprite RoundedSprite()
		{
			//IL_008b: Expected Obj, but got I4
			//IL_0094: Expected Obj, but got I4
			//IL_02d3: Expected Obj, but got I4
			//IL_0142: Unknown result type (might be due to invalid IL or missing references)
			//IL_0147: Expected Obj, but got Unknown
			//IL_0173: Unknown result type (might be due to invalid IL or missing references)
			//IL_0178: Expected Obj, but got Unknown
			//IL_0181: Unknown result type (might be due to invalid IL or missing references)
			//IL_0186: Expected Obj, but got Unknown
			//IL_01e0: Expected VT, but got Ref
			if (_rounded == null)
			{
				bool flag = default;
				Texture2D texture2D = new Texture2D(32, 32, TextureFormat.RGBA32, flag);
				if ((object)texture2D != null)
				{
					texture2D.wrapMode = TextureWrapMode.Clamp;
					Color32[] array = new Color32[1024];
					object obj = 0;
					object obj2 = 0;
					Vector2 vector = default;
					object obj5 = default;
					SpriteMeshType meshType = default;
					Vector4 border = default;
					while (true)
					{
						float num = (float)obj2 + 0.5f;
						object obj3 = 0;
						while (true)
						{
							float num2 = (float)obj3 + 0.5f;
							if (10f > num2 || num2 > 22f)
							{
							}
							if (!(10f > num))
							{
								bool flag2 = !(num > 22f);
								float num3 = num;
								if (!flag2)
								{
									num3 = 22f;
								}
							}
							else
							{
								float num3 = 10f;
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804A2640");
							float num4 = 10f - (float)vector;
							float num5 = num4 + 0.5f;
							if (0f > num5 || num5 > 1f)
							{
							}
							Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"cvttss2si eax,xmm1\"");
							if (array == null)
							{
								break;
							}
							object obj4 = obj + obj3;
							obj3++;
							_ = 65535;
							if ((nint)obj3 < 32)
							{
								continue;
							}
							goto IL_016a;
						}
						break;
						IL_016a:
						obj2++;
						obj += 32;
						if ((nint)obj >= 1024)
						{
							texture2D.SetPixels32(array);
							texture2D.Apply();
							Sprite rounded = Sprite.Create(texture2D, (Rect)(&obj5), vector, 100f, flag ? 1u : 0u, meshType, border);
							_rounded = rounded;
							return _rounded;
						}
					}
				}
				return (Sprite)(object)new NullReferenceException();
			}
			return _rounded;
		}

		unsafe static EEPRoomTooltip()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0271: Expected VT, but got I
			//IL_029b: Expected I, but got Obj
			//IL_02b5: Expected VT, but got I4
			object obj2 = default;
			object obj = (object)(&obj2);
			Room[] rooms = new Room[12];
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45510]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-78]");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45520]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-70]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-60]");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45530]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-58]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-48]");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F454D0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-40]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-30]");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45540]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-28]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-18]");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45580]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-10]");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F454E0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+8]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+18]");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F454F0]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+20]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+30]");
			_ = 0;
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45500]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+38]");
			_ = 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1+48]");
			_ = 0;
			Rooms = rooms;
			_ = 3860274731L;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F45420]");
			HighlightColor = (Color)0;
			_ = 4292996863L;
			Color color = default;
			TipBg = color;
			TipText = color;
			nint num = (nint)typeof(EEPRoomTooltip);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v330 @ rax_v39 (Il2CppClass<WRMY.Lobby.EEPRoomTooltip>)+B8]");
			nint num2 = 0;
			CursorOffset = (Vector2)1102053376;
			_ = 3251634176L;
		}
	}
}

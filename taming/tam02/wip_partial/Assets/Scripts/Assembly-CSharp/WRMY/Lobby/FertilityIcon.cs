using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class FertilityIcon : MonoBehaviour
	{
		[CompilerGenerated]
		private sealed class _003CShake_003Ed__21 : IEnumerator<object>, IEnumerator, IDisposable
		{
			public int _003C_003E1__state;

			private object _003C_003E2__current;

			public FertilityIcon _003C_003E4__this;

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
			public _003CShake_003Ed__21(int _003C_003E1__state)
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
				//IL_0047: Expected F4, but got I4
				//IL_0082: Expected I4, but got I8
				//IL_01ac: Expected I4, but got Obj
				FertilityIcon fertilityIcon = _003C_003E4__this;
				if (_003C_003E1__state == 0)
				{
					_003C_003E1__state = -1;
					_003Ct_003E5__2 = _003C_003E1__state;
					_003CShake_003Ed__21 obj = this;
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
					_003CShake_003Ed__21 obj = null;
				}
				if ((object)_003C_003E4__this != null)
				{
					Vector2 anchoredPosition = default;
					if (0.45f > _003Ct_003E5__2)
					{
						float num2 = _003Ct_003E5__2 * 55f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803B1560");
						if ((object)fertilityIcon._rt != null)
						{
							fertilityIcon._rt.anchoredPosition = anchoredPosition;
							_003C_003E2__current = null;
							_003C_003E1__state = 1;
							return true;
						}
					}
					else if ((object)fertilityIcon._rt != null)
					{
						fertilityIcon._rt.anchoredPosition = anchoredPosition;
						fertilityIcon._shake = null;
						return false;
					}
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

		public SetActive exitButton;

		public SetActive page;

		private const float DotSize = 26f;

		private const float ShakeTime = 0.45f;

		private const float ShakeDistance = 10f;

		private static readonly Color DotColor;

		private static readonly Color LockedTint;

		private Image _image;

		private Text _label;

		private Color _labelColor;

		private GameObject _dot;

		private RectTransform _rt;

		private Vector2 _home;

		private Coroutine _shake;

		private static Sprite _disc;

		private static PlayerData Player
		{
			get
			{
				if (!(DataManager.instance != null))
				{
					return null;
				}
				DataManager instance = DataManager.instance;
				if ((object)DataManager.instance != null)
				{
					return instance.nowPlayer;
				}
				return (PlayerData)(object)new NullReferenceException();
			}
		}

		private void Awake()
		{
			//IL_029b: Expected I, but got Obj
			//IL_00bc: Expected I, but got Obj
			//IL_030c: Expected I, but got Obj
			//IL_017b: Expected I, but got Obj
			//IL_0206: Expected I, but got Obj
			//IL_01af: Expected VT, but got F4
			//IL_01be: Expected VT, but got F4
			Transform transform = base.transform;
			nint num;
			RectTransform rectTransform;
			NullReferenceException ex;
			if ((object)transform == null)
			{
				_rt = null;
			}
			else
			{
				bool flag = (object)transform.GetType() != typeof(RectTransform);
				Transform transform2 = null;
				if (!flag)
				{
					transform2 = transform;
				}
				if ((object)transform2 == null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
					num = (nint)typeof(RectTransform);
					rectTransform = (RectTransform)transform;
					goto IL_0330;
				}
				_rt = (RectTransform)transform2;
				bool flag2 = (object)transform.GetType() != typeof(RectTransform);
				Transform transform3 = null;
				if (!flag2)
				{
					transform3 = transform;
				}
				bool flag3 = (object)transform3 == null;
				num = (nint)typeof(RectTransform);
				ex = (NullReferenceException)(object)transform;
				rectTransform = (RectTransform)(object)typeof(RectTransform);
				if (flag3)
				{
					goto IL_034e;
				}
			}
			rectTransform = _rt;
			bool flag4 = (object)_rt == null;
			num = (nint)typeof(RectTransform);
			if (!flag4)
			{
				Vector2 vector = (_home = _rt.anchoredPosition);
				Image component = GetComponent<Image>();
				_image = component;
				Text componentInChildren = GetComponentInChildren<Text>(includeInactive: true);
				_label = componentInChildren;
				bool flag5 = _label != null;
				bool flag6 = !flag5;
				Vector2 vector2 = vector;
				object obj2 = default;
				object obj;
				if (!flag6)
				{
					bool flag7 = (object)_label == null;
					obj = obj2;
					vector2 = vector;
					num = unchecked((nint)null);
					rectTransform = (RectTransform)(object)_label;
					if (flag7)
					{
						goto IL_0330;
					}
					Color color = _label.color;
					vector2 = (Vector2)color.r;
					_labelColor = (Color)color.r;
				}
				Button component2 = GetComponent<Button>();
				if (!(component2 != null))
				{
					return;
				}
				bool flag8 = (object)component2 == null;
				obj = obj2;
				num = unchecked((nint)null);
				rectTransform = (RectTransform)(object)component2;
				if (!flag8)
				{
					UnityAction unityAction = OnClick;
					bool flag9 = component2.onClick == null;
					obj = obj2;
					num = 0;
					rectTransform = (RectTransform)(object)unityAction;
					if (!flag9)
					{
						component2.onClick.AddListener(unityAction);
						return;
					}
				}
			}
			goto IL_0330;
			IL_0330:
			ex = new NullReferenceException();
			goto IL_034e;
			IL_034e:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}

		private void OnEnable()
		{
			//IL_0062: Expected I, but got Obj
			//IL_00e4: Expected Obj, but got I
			//IL_00bb: Expected I, but got Obj
			//IL_0076: Expected I, but got Obj
			Action b = Refresh;
			Delegate obj = FertilityCycle.Changed;
			while (true)
			{
				Delegate obj2 = Delegate.Combine(obj, b);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					bool flag3 = (object)obj3 == null;
					nint num = (nint)typeof(Action);
					Delegate obj4 = null;
					if (flag3)
					{
						break;
					}
				}
				nint num2 = (nint)typeof(FertilityCycle);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v195 @ rcx_v13 (Il2CppClass<WRMY.Lobby.FertilityCycle>)+B8]");
				object obj5 = (nint)0 + (nint)96;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag4 = (object)obj2 != obj;
				obj = obj2;
				if (!flag4)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 169 Invalid \"Jump target not found in method: 0x1804EEBE0\"");
					nint num = unchecked((nint)null);
					Delegate obj4 = obj2;
					break;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
		}

		private void OnDisable()
		{
			//IL_0062: Expected I, but got Obj
			//IL_013f: Expected Obj, but got I
			Action value = Refresh;
			Delegate obj = FertilityCycle.Changed;
			Delegate obj5 = default;
			Vector2 anchoredPosition = default;
			while (true)
			{
				Delegate obj2 = Delegate.Remove(obj, value);
				bool flag = (object)obj2 == null;
				Delegate obj3 = null;
				if (!flag)
				{
					bool flag2 = (object)obj2.GetType() != typeof(Action);
					obj3 = null;
					if (!flag2)
					{
						obj3 = obj2;
					}
					if ((object)obj3 == null)
					{
						break;
					}
				}
				nint num = (nint)typeof(FertilityCycle);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v197 @ rcx_v12 (Il2CppClass<WRMY.Lobby.FertilityCycle>)+B8]");
				object obj4 = (nint)0 + (nint)96;
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803320F0");
				bool flag3 = (object)obj5 != obj;
				obj = obj5;
				if (!flag3)
				{
					if (_shake != null)
					{
						StopCoroutine(_shake);
						_shake = null;
					}
					if (_rt != null)
					{
						_rt.anchoredPosition = anchoredPosition;
					}
					return;
				}
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			throw new NullReferenceException();
		}

		private unsafe void Refresh()
		{
			//IL_006b: Expected Obj, but got I4
			//IL_00dd: Expected VT, but got I
			//IL_00f6: Expected VT, but got Ref
			//IL_0162: Expected VT, but got Ref
			PlayerData player = Player;
			PlayerData playerData;
			if (player == null)
			{
				playerData = player;
			}
			else if (player.fertilityUnlocked)
			{
				playerData = (PlayerData)1;
			}
			else
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804EC260");
				PlayerData playerData2 = default;
				playerData = playerData2;
			}
			Color color2 = default;
			if (_image != null)
			{
				Color color;
				if (playerData != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
					color = (Color)0;
				}
				else
				{
					color = LockedTint;
				}
				_image.color = (Color)(&color2);
				color2 = color;
			}
			if (_label != null)
			{
				if (playerData == null)
				{
					Color color3 = default;
					color2 = color3;
				}
				_label.color = (Color)(&color2);
			}
			if (_dot == null)
			{
				GameObject dot = MakeDot();
				_dot = dot;
			}
			PlayerData player2 = Player;
			bool active;
			if (player2 != null && player2.fertilityUnlocked)
			{
				bool flag = !player2.fertilityPageSeen;
				active = flag;
			}
			else
			{
				active = false;
			}
			_dot.SetActive(active);
		}

		private void OnClick()
		{
			PlayerData player = Player;
			if (player != null)
			{
				if (!player.fertilityUnlocked)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804EC260");
					object obj = default;
					if (obj == null)
					{
						goto IL_00f4;
					}
				}
				if (exitButton != null)
				{
					exitButton.False();
				}
				if (page != null)
				{
					page.True();
				}
				return;
			}
			goto IL_00f4;
			IL_00f4:
			if (_shake != null)
			{
				StopCoroutine(_shake);
			}
			_003CShake_003Ed__21 obj2 = new _003CShake_003Ed__21(0);
			obj2._003C_003E1__state = 0;
			obj2._003C_003E4__this = this;
			Coroutine shake = StartCoroutine(obj2);
			_shake = shake;
		}

		[IteratorStateMachine(typeof(_003CShake_003Ed__21))]
		private IEnumerator Shake()
		{
			_003CShake_003Ed__21 obj = new _003CShake_003Ed__21(0);
			obj._003C_003E1__state = 0;
			obj._003C_003E4__this = this;
			return obj;
		}

		private unsafe GameObject MakeDot()
		{
			//IL_0014: Expected VT, but got Obj
			//IL_0072: Expected I, but got Obj
			//IL_0082: Expected Obj, but got I
			//IL_00b3: Expected Obj, but got I
			//IL_010c: Expected VT, but got Obj
			//IL_014d: Expected I, but got Obj
			//IL_015d: Expected Obj, but got I
			//IL_018e: Expected Obj, but got I
			//IL_01e7: Expected VT, but got Obj
			//IL_0228: Expected I, but got Obj
			//IL_0238: Expected Obj, but got I
			//IL_0269: Expected Obj, but got I
			//IL_02eb: Expected Obj, but got I4
			//IL_032f: Expected Obj, but got I4
			//IL_05a1: Expected Obj, but got I4
			//IL_05d3: Expected I, but got Obj
			//IL_0407: Expected Obj, but got I4
			//IL_040d: Expected Obj, but got I
			//IL_0435: Expected VT, but got Ref
			//IL_043d: Expected I, but got Obj
			//IL_044d: Expected Obj, but got I
			//IL_047d: Expected VT, but got I
			//IL_049e: Expected Obj, but got I4
			//IL_04a4: Expected Obj, but got I
			//IL_04bf: Expected VT, but got Ref
			Type[] array = new Type[3];
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(RectTransform));
			bool flag = array == null;
			string text = null;
			NullReferenceException ex;
			if (!flag)
			{
				bool flag2 = (object)typeFromHandle == null;
				string text2 = null;
				Type typeFromHandle2 = typeof(RectTransform);
				if (!flag2)
				{
					nint num = (nint)array;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v203 @ rdx_v43 (Il2CppClass<System.Type[]>)+40]");
					text2 = (string)0;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					object obj = default;
					bool flag3 = obj == null;
					typeFromHandle2 = typeFromHandle;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v203 @ rdx_v43 (Il2CppClass<System.Type[]>)+40]");
					string text3 = (string)0;
					Type type = typeFromHandle;
					if (flag3)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
						Type type2 = default;
						throw type2;
					}
				}
				if (array.Length > 0)
				{
					array[0] = typeFromHandle;
					Type typeFromHandle3 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Image));
					bool flag4 = (object)typeFromHandle3 == null;
					text2 = null;
					typeFromHandle2 = typeof(Image);
					if (!flag4)
					{
						nint num2 = (nint)array;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v417 @ rdx_v41 (Il2CppClass<System.Type[]>)+40]");
						text2 = (string)0;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
						object obj2 = default;
						bool flag5 = obj2 == null;
						typeFromHandle2 = typeFromHandle3;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v417 @ rdx_v41 (Il2CppClass<System.Type[]>)+40]");
						string text4 = (string)0;
						Type type3 = typeFromHandle3;
						if (flag5)
						{
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
							Type type4 = default;
							throw type4;
						}
					}
					if (array.Length > 1)
					{
						array[1] = typeFromHandle3;
						Type typeFromHandle4 = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(Outline));
						bool flag6 = (object)typeFromHandle4 == null;
						text2 = null;
						typeFromHandle2 = typeof(Outline);
						if (!flag6)
						{
							nint num3 = (nint)array;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v506 @ rdx_v39 (Il2CppClass<System.Type[]>)+40]");
							text2 = (string)0;
							Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
							object obj3 = default;
							bool flag7 = obj3 == null;
							typeFromHandle2 = typeFromHandle4;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v506 @ rdx_v39 (Il2CppClass<System.Type[]>)+40]");
							string text5 = (string)0;
							Type type5 = typeFromHandle4;
							if (flag7)
							{
								Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032C370");
								object obj4 = default;
								throw obj4;
							}
						}
						if (array.Length > 2)
						{
							array[2] = typeFromHandle4;
							GameObject gameObject = new GameObject("NewDot", array);
							bool flag8 = (object)gameObject == null;
							Type[] array2 = array;
							object obj5 = 0;
							text = "NewDot";
							if (!flag8)
							{
								Transform transform = gameObject.transform;
								bool flag9 = (object)transform == null;
								array2 = array;
								obj5 = 0;
								if (!flag9)
								{
									bool flag10 = (object)transform.GetType() != typeof(RectTransform);
									Transform transform2 = null;
									if (!flag10)
									{
										transform2 = transform;
									}
									bool flag11 = (object)transform2 == null;
									array2 = array;
									obj5 = 0;
									text = (string)(object)typeof(RectTransform);
									ex = (NullReferenceException)(object)transform;
									if (flag11)
									{
										goto IL_0627;
									}
									Transform parent = base.transform;
									transform2.SetParent(parent, worldPositionStays: false);
									Vector2 vector = default;
									((RectTransform)transform2).anchorMax = vector;
									((RectTransform)transform2).anchorMin = vector;
									((RectTransform)transform2).pivot = vector;
									nint num4 = (nint)typeof(Vector2);
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v604 @ rax_v39 (Il2CppClass<UnityEngine.Vector2>)+B8]");
									nint num5 = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v605 @ rcx_v34 (Il2CppStaticFields<UnityEngine.Vector2>)+C]");
									float num6 = 0f * 26f;
									((RectTransform)transform2).sizeDelta = vector;
									((RectTransform)transform2).anchoredPosition = vector;
									Image component = gameObject.GetComponent<Image>();
									Sprite sprite = Disc();
									bool flag12 = (object)component == null;
									Vector2 vector2 = vector;
									float num7 = -8f;
									array2 = null;
									obj5 = 0;
									text = (string)0;
									if (!flag12)
									{
										component.sprite = sprite;
										Vector2 vector3 = default;
										component.color = (Color)(&vector3);
										nint num8 = (nint)component;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v649 @ r8_v14 (Il2CppClass<UnityEngine.UI.Image>)+2D0]");
										array2 = (Type[])0;
										component.raycastTarget = false;
										Outline component2 = gameObject.GetComponent<Outline>();
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CC0]");
										vector2 = (Vector2)0;
										bool flag13 = (object)component2 == null;
										num7 = -8f;
										obj5 = 0;
										text = (string)0;
										if (!flag13)
										{
											component2.effectColor = (Color)(&vector3);
											component2.effectDistance = vector;
											return gameObject;
										}
									}
								}
								else
								{
									Transform transform3 = base.transform;
									text = null;
								}
							}
							goto IL_04f2;
						}
					}
				}
				throw new IndexOutOfRangeException();
			}
			goto IL_04f2;
			IL_04f2:
			ex = new NullReferenceException();
			goto IL_0627;
			IL_0627:
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
			GameObject result = default;
			return result;
		}

		private unsafe static Sprite Disc()
		{
			//IL_0092: Expected F4, but got I4
			//IL_00ac: Expected VT, but got Ref
			//IL_00d2: Expected Obj, but got I4
			//IL_010e: Expected Obj, but got I4
			//IL_0143: Expected VT, but got Ref
			if (_disc == null)
			{
				bool mipChain = default;
				Texture2D texture2D = new Texture2D(64, 64, TextureFormat.RGBA32, mipChain);
				int num = 0;
				TextureFormat textureFormat = TextureFormat.RGBA32;
				object obj = default;
				bool flag2;
				do
				{
					int num2 = 0;
					bool flag;
					do
					{
						float num3 = (float)num2 + 0.5f;
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804A2640");
						float num4 = 31f - num3;
						float num5 = num4 + 0.5f;
						if (!(0f > num5))
						{
							if (num5 > 1f)
							{
								num5 = 1f;
							}
						}
						else
						{
							num5 = 0f;
						}
						if ((object)texture2D != null)
						{
							texture2D.SetPixel(num2, num, (Color)(&obj));
							num2++;
							flag = num2 < 64;
							obj = 1065353216;
							textureFormat = (TextureFormat)(int)(&obj);
							continue;
						}
						return (Sprite)(object)new NullReferenceException();
					}
					while (flag);
					num++;
					flag2 = num < 64;
					obj = 1065353216;
					textureFormat = (TextureFormat)(int)(&obj);
				}
				while (flag2);
				texture2D.Apply();
				Vector2 pivot = default;
				Sprite disc = Sprite.Create(texture2D, (Rect)(&obj), pivot, 100f);
				_disc = disc;
				return _disc;
			}
			return _disc;
		}

		static FertilityIcon()
		{
			//IL_001f: Expected VT, but got I
			Color dotColor = default;
			DotColor = dotColor;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F456B0]");
			LockedTint = (Color)0;
		}
	}
}

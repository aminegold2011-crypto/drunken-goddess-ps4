using System;
using System.Collections;
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	public class SpeakerFocus : MonoBehaviour
	{
		private class Actor
		{
			public RectTransform rect;

			public Vector3 baseScale;

			public Vector2 basePos;

			public float bottomY;

			public float topY;

			public Graphic[] graphics;

			public Color[] baseColors;

			public float focus = 1f;

			public bool wasActive;

			public Vector2 stageOffset;

			public float stageScale = 1f;
		}

		public bool useFocus = true;

		public static bool Suspended;

		[Tooltip("Brightness of characters who are not speaking (1 = unchanged)")]
		[Range(0f, 1f)]
		public float dimBrightness = 0.6f;

		[Tooltip("Scale of characters who are not speaking")]
		public float dimScale = 0.97f;

		[Tooltip("Extra vertical move of characters who are not speaking (canvas units, minus = down)")]
		public float dimOffsetY;

		[Tooltip("Seconds for the change")]
		public float duration = 0.2f;

		[Tooltip("Cast name of the player (on \"me\" lines everyone else steps back)")]
		public string playerCast = "Player";

		private const string NamesFile = "Localization/SpeakerNames";

		private readonly Dictionary<Transform, Actor> _actors;

		private static readonly Dictionary<Transform, Vector2> Nudges;

		private static readonly Dictionary<Transform, float> Zooms;

		private Dictionary<string, string> _nameToCast;

		private string _speaker;

		public static void SetNudge(Transform character, Vector2 offset)
		{
			//IL_0048: Expected I, but got Obj
			//IL_0066: Expected Obj, but got VT
			//IL_0076: Unknown result type (might be due to invalid IL or missing references)
			//IL_007b: Expected Obj, but got Unknown
			//IL_00ab: Invalid comparison between F4 and Obj
			nint num = (nint)typeof(Vector2);
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v50 @ rax_v3 (Il2CppClass<UnityEngine.Vector2>)+B8]");
			nint num2 = 0;
			object obj = offset - Vector2.zero;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v51 @ rcx_v3 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
			object obj3 = default;
			object obj2 = obj3 - 0;
			object obj4 = obj * obj;
			object obj5 = obj2 * obj2;
			object obj6 = obj5 + obj4;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)9.9999994E-11f) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj6))
			{
				((Dictionary<object, Vector2>)(object)Nudges)[(object)character] = offset;
			}
			else
			{
				bool flag = Nudges.Remove(character);
			}
		}

		public static void SetZoom(Transform character, float zoom)
		{
			//IL_00b9: Unknown result type (might be due to invalid IL or missing references)
			//IL_00be: Expected Obj, but got Unknown
			//IL_00cf: Unknown result type (might be due to invalid IL or missing references)
			//IL_00d4: Expected Obj, but got Unknown
			//IL_0064: Unknown result type (might be due to invalid IL or missing references)
			//IL_0069: Expected Obj, but got Unknown
			//IL_010b: Invalid comparison between F4 and Obj
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj = zoom & 0;
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj2 = 1f & 0;
			float num = 1f - zoom;
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2))
			{
				obj = obj2;
			}
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
			object obj3 = num & 0;
			float num2 = (float)obj * 1E-06f;
			float num3 = Mathf.Epsilon * 8f;
			if (num2 < num3)
			{
				num2 = num3;
			}
			if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num2) <= System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
			{
				((Dictionary<object, float>)(object)Zooms)[(object)character] = zoom;
			}
			else
			{
				bool flag = Zooms.Remove(character);
			}
		}

		public static float GetZoom(Transform character)
		{
			if (Zooms.TryGetValue(character, out var value))
			{
				return value;
			}
			return 1f;
		}

		[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
		private static void Register()
		{
			UnityAction<Scene, LoadSceneMode> value = (UnityAction<Scene, LoadSceneMode>)(object)new UnityAction<Scene, System.Int32Enum>(OnSceneLoaded);
			SceneManager.sceneLoaded -= value;
			UnityAction<Scene, LoadSceneMode> value2 = (UnityAction<Scene, LoadSceneMode>)(object)new UnityAction<Scene, System.Int32Enum>(OnSceneLoaded);
			SceneManager.sceneLoaded += value2;
		}

		private static void OnSceneLoaded(Scene scene, LoadSceneMode mode)
		{
			//IL_0021: Expected Obj, but got I4
			//IL_002a: Expected Obj, but got I4
			//IL_0141: Unknown result type (might be due to invalid IL or missing references)
			//IL_0146: Expected Obj, but got Unknown
			RectTransform[] array = UnityEngine.Object.FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None);
			object obj = 0;
			object obj2 = 0;
			object obj3 = default;
			while ((nint)obj2 < array.Length)
			{
				string text = array[obj].name;
				if (text == "StandingCG")
				{
					GameObject gameObject = array[obj].gameObject;
					Scene scene2 = gameObject.scene;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @181B8AB00");
					if (obj3 != null)
					{
						SpeakerFocus component = array[obj].GetComponent<SpeakerFocus>();
						if (component == null)
						{
							GameObject gameObject2 = array[obj].gameObject;
							SpeakerFocus speakerFocus = gameObject2.AddComponent<SpeakerFocus>();
						}
					}
				}
				obj++;
				obj2 = obj;
			}
		}

		private void OnEnable()
		{
			Action<string> value = OnSpeaker;
			DialogueManager.SpeakerChanged += value;
		}

		private void OnDisable()
		{
			Action<string> value = OnSpeaker;
			DialogueManager.SpeakerChanged -= value;
		}

		private void OnSpeaker(string speaker)
		{
			_speaker = speaker;
			if (speaker == null)
			{
				Suspended = false;
				Zooms.Clear();
			}
		}

		private void OnDestroy()
		{
			//IL_00a5: Expected I, but got Obj
			Dictionary<Transform, Actor>.ValueCollection values = _actors.Values;
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180B69100");
			Dictionary<Transform, Actor>.ValueCollection.Enumerator enumerator = default;
			Actor actor = default;
			while (true)
			{
				if (!enumerator.MoveNext())
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1803F2F90");
					return;
				}
				nint num = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v217 @ rax_v10 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				nint num2 = 0;
				if (actor == null)
				{
					break;
				}
				actor.stageOffset = Vector2.zero;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v83 @ rcx_v9 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				_ = 0;
				actor.stageScale = 1f;
				Apply(actor, 1f);
			}
			throw new NullReferenceException();
		}

		private unsafe void LateUpdate()
		{
			//IL_05f3: Expected Obj, but got Ref
			//IL_060f: Expected Obj, but got Ref
			//IL_014c: Expected Obj, but got I4
			//IL_074c: Expected I, but got Obj
			//IL_00fd: Expected Obj, but got I
			//IL_01bc: Expected I, but got Obj
			//IL_01cc: Expected Obj, but got I
			//IL_0200: Expected I, but got Obj
			//IL_020e: Expected I, but got Obj
			//IL_0186: Expected Obj, but got I
			//IL_019d: Unknown result type (might be due to invalid IL or missing references)
			//IL_01a2: Expected Obj, but got Unknown
			//IL_022c: Expected Obj, but got I
			//IL_0269: Expected I, but got Obj
			//IL_0277: Expected I, but got Obj
			//IL_02b0: Expected I, but got Obj
			//IL_0110: Unknown result type (might be due to invalid IL or missing references)
			//IL_0115: Expected Obj, but got Unknown
			//IL_0330: Expected I, but got Obj
			//IL_0335: Expected I, but got Obj
			//IL_0343: Expected I, but got Obj
			//IL_034b: Expected I, but got Obj
			//IL_038b: Expected I, but got Obj
			//IL_0390: Expected I, but got Obj
			//IL_03c4: Expected I, but got Obj
			//IL_030f: Expected I, but got Obj
			//IL_03f4: Expected I, but got Obj
			//IL_04a2: Expected I, but got Obj
			//IL_044c: Expected I, but got Obj
			//IL_0532: Expected I, but got Obj
			//IL_0439: Expected I, but got Obj
			//IL_0555: Expected F4, but got VT
			//IL_0565: Expected F4, but got I
			//IL_0598: Expected I, but got Obj
			//IL_0826: Expected I, but got Obj
			//IL_083f: Expected F4, but got VT
			//IL_084f: Expected F4, but got I
			//IL_0813: Expected I, but got Obj
			float num = duration;
			float num2;
			float num3;
			if (duration > 0f)
			{
				num = Time.unscaledDeltaTime;
				num2 = num / duration;
				num3 = 1f;
			}
			else
			{
				num3 = 1f;
				num2 = 1f;
			}
			Transform transform = base.transform;
			IEnumerator enumerator = transform.GetEnumerator();
			ChatStageCast layout = null;
			object obj = default;
			object obj2 = default;
			object obj13 = default;
			object obj14 = default;
			Transform transform3 = default;
			object obj17 = default;
			object obj18 = default;
			while (true)
			{
				object obj4;
				object obj10;
				if (obj != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					if (obj2 != null)
					{
						bool flag = obj == null;
						Transform transform2 = null;
						if (flag)
						{
							goto IL_0699;
						}
						object obj3 = obj;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v182 @ r10_v5+12E]");
						if ((nint)0 >= (nint)0)
						{
							goto IL_0139;
						}
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v182 @ r10_v5+B0]");
						obj4 = 0;
						ChatStageCast chatStageCast = null;
						while (true)
						{
							object obj5 = (object)chatStageCast + (object)chatStageCast;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v476 @ r8_v7+v429 @ rax_v69*8]");
							if (0 == (nint)typeof(IEnumerator))
							{
								break;
							}
							chatStageCast = (ChatStageCast)(chatStageCast + 1);
							ChatStageCast chatStageCast2 = chatStageCast;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v182 @ r10_v5+12E]");
							if ((nint)chatStageCast2 < 0)
							{
								continue;
							}
							goto IL_0139;
						}
						object obj6 = (object)chatStageCast + (object)chatStageCast;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v476 @ r8_v7+8+v469 @ rcx_v49*8]");
						object obj7 = (nint)0 + (nint)1;
						object obj8 = obj7 << 4;
						object obj9 = obj8 + 312;
						obj10 = obj9 + obj3;
						goto IL_0734;
					}
					object obj11 = (object)(&obj);
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9C0");
					Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm8,8\"");
					object obj12 = (object)(&obj);
					obj12 = obj13;
					if (obj13 != null)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180002430");
					}
					return;
				}
				throw new NullReferenceException();
				IL_0139:
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180335080");
				obj4 = 1;
				obj10 = obj14;
				goto IL_0734;
				IL_0734:
				Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v477 @ rdx_v12] (should have been resolved before IL gen)");
				nint num4 = (nint)typeof(Transform);
				Transform transform4;
				if ((object)transform3 == null)
				{
					transform4 = null;
					goto IL_0285;
				}
				nint num5 = (nint)transform3;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v496 @ rdx_v14 (Il2CppClass<UnityEngine.Transform>)+130]");
				object obj15 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v382 @ r8_v8 (Il2CppClass<UnityEngine.Transform>)+130]");
				nint num6 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v496 @ rdx_v14 (Il2CppClass<UnityEngine.Transform>)+130]");
				bool flag2 = num6 < 0;
				Transform transform5 = transform3;
				nint num7 = (nint)typeof(IEnumerator);
				nint num8 = (nint)typeof(Transform);
				if (!flag2)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v382 @ r8_v8 (Il2CppClass<UnityEngine.Transform>)+C8]");
					object obj16 = 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v548 @ rax_v64+FFFFFFF8+v510 @ rax_v63*8]");
					bool flag3 = 0 != (nint)typeof(Transform);
					transform4 = transform3;
					transform5 = transform3;
					num7 = (nint)typeof(IEnumerator);
					num8 = (nint)typeof(Transform);
					if (!flag3)
					{
						goto IL_0285;
					}
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @18032B9E0");
				goto IL_0699;
				IL_0699:
				throw new NullReferenceException();
				IL_0285:
				Actor actor = GetActor(transform4);
				bool flag4 = actor == null;
				nint num9 = (nint)typeof(IEnumerator);
				if (flag4)
				{
					continue;
				}
				float num10;
				nint num11;
				float num12;
				if (useFocus && !Suspended)
				{
					string cast = transform4.name;
					num = Target(cast);
					num10 = num;
					num11 = unchecked((nint)null);
				}
				else
				{
					bool flag5 = (object)transform4 == null;
					num10 = num3;
					num11 = unchecked((nint)null);
					num5 = unchecked((nint)null);
					num7 = (nint)typeof(IEnumerator);
					num8 = (nint)transform4;
					num12 = num;
					if (flag5)
					{
						transform5 = transform4;
						num = num12;
						throw new NullReferenceException();
					}
				}
				GameObject gameObject = transform4.gameObject;
				bool flag6 = (object)gameObject == null;
				num7 = (nint)typeof(IEnumerator);
				num8 = unchecked((nint)null);
				bool activeInHierarchy;
				float num13;
				float num14;
				if (!flag6)
				{
					activeInHierarchy = gameObject.activeInHierarchy;
					bool flag7 = !activeInHierarchy;
					num7 = (nint)typeof(IEnumerator);
					if (!flag7)
					{
						bool flag8 = !actor.wasActive;
						num7 = (nint)typeof(IEnumerator);
						if (!flag8)
						{
							num = Mathf.MoveTowards(actor.focus, num10, num2);
							num13 = num10;
							num14 = num2;
							num10 = num;
							num7 = unchecked((nint)null);
						}
					}
					actor.focus = num10;
					actor.wasActive = activeInHierarchy;
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804CDF20");
					nint num16;
					if (obj17 == null)
					{
						nint num15 = (nint)typeof(ChatStage);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v840 @ rax_v54 (Il2CppClass<WRMY.Lobby.ChatStage>)+B8]");
						num16 = 0;
						if (!ChatStage.Preview)
						{
							goto IL_04b8;
						}
					}
					string cast2 = transform4.name;
					bool flag9 = ChatStage.TryGet(cast2, out layout);
					num11 = unchecked((nint)null);
					num16 = (nint)(&layout);
					if (!flag9)
					{
						goto IL_04b8;
					}
					bool flag10 = layout == null;
					num11 = unchecked((nint)null);
					num8 = (nint)(&layout);
					if (!flag10)
					{
						num = (float)layout.offset;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v166 @ stack_18_v3 (WRMY.Lobby.ChatStageCast)+1C]");
						num13 = 0f;
						actor.stageOffset = layout.offset;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v166 @ stack_18_v3 (WRMY.Lobby.ChatStageCast)+1C]");
						_ = 0;
						bool flag11 = layout == null;
						num11 = unchecked((nint)null);
						num8 = (nint)(&layout);
						if (flag11)
						{
							break;
						}
						num = layout.scale;
						if (!(layout.scale > 0f))
						{
							num = num3;
						}
						actor.stageScale = num;
						goto IL_07ee;
					}
					throw new NullReferenceException();
				}
				num5 = num11;
				num12 = num;
				throw new NullReferenceException();
				IL_04b8:
				if (activeInHierarchy)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804CDF20");
					if (obj18 == null && !ChatStage.Preview)
					{
						goto IL_07ee;
					}
				}
				nint num17 = (nint)typeof(Vector2);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v957 @ rax_v45 (Il2CppClass<UnityEngine.Vector2>)+B8]");
				nint num18 = 0;
				num = (float)Vector2.zero;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v958 @ rcx_v33 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				num13 = 0f;
				actor.stageOffset = Vector2.zero;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v958 @ rcx_v33 (Il2CppStaticFields<UnityEngine.Vector2>)+4]");
				_ = 0;
				actor.stageScale = 1f;
				goto IL_07ee;
				IL_07ee:
				num14 = actor.focus;
				Apply(actor, actor.focus);
				num9 = unchecked((nint)null);
			}
			throw new NullReferenceException();
		}

		private float Target(string cast)
		{
			//IL_0108: Expected F4, but got I4
			if (_speaker != null)
			{
				string speaker = _speaker;
				if (speaker.Length != 0)
				{
					if (_nameToCast == null)
					{
						LoadNames();
					}
					string key = speaker.Trim();
					if (((Dictionary<object, object>)(object)_nameToCast).TryGetValue((object)key, out object value) && value != null)
					{
						string value2 = (string)(((string)value == playerCast) ? playerCast : value);
						if (cast.StartsWith(value2, StringComparison.OrdinalIgnoreCase))
						{
							return 1f;
						}
					}
				}
				return 0f;
			}
			return 1f;
		}

		private float PlayerCastFocused(string cast)
		{
			//IL_003d: Expected F4, but got I4
			if (cast.StartsWith(playerCast, StringComparison.OrdinalIgnoreCase))
			{
				return 1f;
			}
			return 0f;
		}

		private string SpeakerCast(string speaker)
		{
			if (_nameToCast == null)
			{
				LoadNames();
			}
			if (speaker != null)
			{
				string key = speaker.Trim();
				if (_nameToCast != null)
				{
					bool flag = ((Dictionary<object, object>)(object)_nameToCast).TryGetValue((object)key, out object value);
					bool flag2 = !flag;
					object result = null;
					if (!flag2)
					{
						result = value;
					}
					return (string)result;
				}
			}
			return (string)(object)new NullReferenceException();
		}

		private unsafe Actor GetActor(Transform child)
		{
			//IL_000e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0013: Expected Ref, but got Unknown
			//IL_005e: Expected Obj, but got I
			//IL_0073: Expected Obj, but got I
			//IL_0729: Expected Obj, but got I
			//IL_0209: Expected VT, but got F4
			//IL_023a: Expected VT, but got I
			//IL_024f: Expected VT, but got I
			//IL_029a: Expected Obj, but got I
			//IL_00e7: Expected Obj, but got I
			//IL_02af: Expected Obj, but got I
			//IL_012b: Expected Obj, but got I
			//IL_014d: Expected I, but got Obj
			//IL_0102: Unknown result type (might be due to invalid IL or missing references)
			//IL_0107: Expected Obj, but got Unknown
			//IL_02e3: Expected Obj, but got I
			//IL_0786: Expected Obj, but got I
			//IL_042e: Expected Obj, but got I
			//IL_0456: Expected Obj, but got I
			//IL_0330: Expected Obj, but got I
			//IL_046b: Expected Obj, but got I
			//IL_0474: Expected Obj, but got I4
			//IL_047d: Expected Obj, but got I4
			//IL_0486: Expected Obj, but got I4
			//IL_0367: Expected Obj, but got I
			//IL_06f6: Expected Obj, but got I
			//IL_037d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0382: Expected Obj, but got Unknown
			//IL_0714: Expected Obj, but got I
			//IL_04ea: Expected Obj, but got I
			//IL_03c1: Expected VT, but got Obj
			//IL_03ca: Unknown result type (might be due to invalid IL or missing references)
			//IL_03cf: Expected Obj, but got Unknown
			//IL_03d8: Unknown result type (might be due to invalid IL or missing references)
			//IL_03dd: Expected Obj, but got Unknown
			//IL_03ff: Expected Obj, but got I
			//IL_0515: Expected Obj, but got I
			//IL_051e: Expected Obj, but got I4
			//IL_06d4: Unknown result type (might be due to invalid IL or missing references)
			//IL_06d9: Expected Obj, but got Unknown
			//IL_054d: Unknown result type (might be due to invalid IL or missing references)
			//IL_0552: Expected VT, but got Unknown
			//IL_055b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0560: Expected Obj, but got Unknown
			//IL_0694: Expected Obj, but got I
			//IL_06bd: Expected Obj, but got I
			//IL_06c6: Expected Obj, but got I4
			//IL_05c6: Expected Obj, but got I
			//IL_0794: Unknown result type (might be due to invalid IL or missing references)
			//IL_0799: Expected Obj, but got Unknown
			//IL_079e: Expected I, but got Obj
			//IL_05e0: Invalid comparison between I and F4
			//IL_0665: Unknown result type (might be due to invalid IL or missing references)
			//IL_066a: Expected Obj, but got Unknown
			//IL_067a: Expected Obj, but got I
			//IL_067f: Expected I, but got Obj
			//IL_0609: Invalid comparison between F4 and I
			//IL_0633: Unknown result type (might be due to invalid IL or missing references)
			//IL_0638: Expected Obj, but got Unknown
			//IL_0648: Expected Obj, but got I
			//IL_064d: Expected I, but got Obj
			_ = 0;
			object obj = default;
			bool flag = ((Dictionary<object, object>)(object)_actors).TryGetValue((object)child, out *(object*)(obj + 48));
			bool flag2 = !flag;
			UnityEngine.Object obj2 = null;
			nint num = 0;
			if (!flag2)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
				object obj3 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v100 @ rdi_v10+38]");
				object obj4 = 0;
				UnityEngine.Object obj5 = null;
				UnityEngine.Object obj6 = null;
				while (true)
				{
					UnityEngine.Object obj7 = obj6;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v101 @ rdi_v11+18]");
					if ((nint)obj7 >= 0)
					{
						break;
					}
					UnityEngine.Object obj8 = obj5;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v101 @ rdi_v11+18]");
					if ((nint)obj8 < 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v101 @ rdi_v11+20+v90 @ rbx_v19 (UnityEngine.Object)*8]");
						if (!((UnityEngine.Object)0 == null))
						{
							obj5 = (UnityEngine.Object)(obj5 + 1);
							obj6 = obj5;
							continue;
						}
						goto IL_0114;
					}
					goto IL_0768;
				}
				goto IL_0719;
			}
			goto IL_0743;
			IL_0114:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
			Apply((Actor)0, 1f);
			bool flag3 = ((Dictionary<object, object>)(object)_actors).Remove((object)child);
			obj2 = null;
			num = unchecked((nint)null);
			goto IL_0743;
			IL_0743:
			bool flag4 = (object)child == null;
			UnityEngine.Object obj9 = obj2;
			if (!flag4)
			{
				bool flag5 = (object)child.GetType() != typeof(RectTransform);
				obj9 = obj2;
				if (!flag5)
				{
					obj9 = child;
				}
			}
			if (obj9 != null)
			{
				Actor actor = new Actor();
				actor.focus = 1f;
				actor.stageScale = 1f;
				actor.rect = (RectTransform)obj9;
				Vector3 localScale = ((Transform)obj9).localScale;
				actor.baseScale = (Vector3)localScale.x;
				_ = localScale.z;
				Vector2 anchoredPosition = ((RectTransform)obj9).anchoredPosition;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+40]");
				Vector2 vector = (Vector2)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+40]");
				actor.basePos = (Vector2)0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+44]");
				_ = 0;
				Graphic[] componentsInChildren = child.GetComponentsInChildren<Graphic>(includeInactive: true);
				actor.graphics = componentsInChildren;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
				object obj10 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v92 @ rbx_v7+38]");
				object obj11 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v111 @ rdx_v13+18]");
				Color[] array = new Color[0];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
				object obj12 = 0;
				UnityEngine.Object obj13 = obj2;
				UnityEngine.Object obj14 = obj2;
				object obj23 = default;
				while (true)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ rax_v23+38]");
					object obj15 = 0;
					UnityEngine.Object obj16 = obj14;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v167 @ rcx_v20+18]");
					if ((nint)obj16 >= 0)
					{
						break;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v147 @ rax_v23+40]");
					object obj17 = 0;
					UnityEngine.Object obj18 = obj13;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v167 @ rcx_v20+18]");
					if ((nint)obj18 < 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v167 @ rcx_v20+20+v94 @ rbx_v9 (UnityEngine.Object)*8]");
						object obj19 = 0;
						object obj20 = obj19;
						object obj21 = obj - 40;
						Cpp2ILHelpers.NoteDecompilerIssue("Indirect call: [v793 @ r8_v21+298] (should have been resolved before IL gen)");
						UnityEngine.Object obj22 = obj13;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v104 @ rdi_v8+18]");
						if ((nint)obj22 < 0)
						{
							vector = (Vector2)obj23;
							UnityEngine.Object obj24 = (UnityEngine.Object)(obj13 + 1);
							object obj25 = obj13 + 2;
							object obj26 = obj25 + obj25;
							Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
							obj12 = 0;
							obj13 = obj24;
							obj14 = obj24;
							continue;
						}
					}
					goto IL_0768;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
				object obj27 = 0;
				Vector3[] array2 = new Vector3[4];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
				object value = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ r8_v11 (System.Object)+38]");
				object obj28 = 0;
				object obj29 = 0;
				object obj30 = 0;
				object obj31 = 0;
				while (true)
				{
					object obj32 = obj30;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ r15_v5+18]");
					if ((nint)obj32 >= 0)
					{
						break;
					}
					object obj33 = obj31;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ r15_v5+18]");
					if ((nint)obj33 < 0)
					{
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v66 @ r15_v5+20+v187 @ r14_v7*8]");
						RectTransform rectTransform = ((Graphic)0).rectTransform;
						rectTransform.GetWorldCorners(array2);
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
						value = 0;
						object obj34 = 0;
						while ((nint)obj34 < array2.Length)
						{
							if ((nint)obj34 < array2.Length)
							{
								Vector3 position = (Vector3)(obj - 56);
								object obj35 = obj34 * 2;
								object obj36 = obj34 + obj35;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v152 @ rax_v25 (UnityEngine.Vector3[])+20+v878 @ rax_v35*4]");
								_ = 0;
								Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v152 @ rax_v25 (UnityEngine.Vector3[])+28+v878 @ rax_v35*4]");
								_ = 0;
								Vector3 vector2 = ((Transform)obj9).InverseTransformPoint(position);
								if (obj29 != null)
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
									value = 0;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ r8_v11 (System.Object)+2C]");
									if (0f > vector2.y)
									{
										_ = vector2.y;
										obj34++;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
										value = 0;
										num = unchecked((nint)null);
										continue;
									}
									float y = vector2.y;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v130 @ r8_v11 (System.Object)+30]");
									if (y > 0f)
									{
										_ = vector2.y;
										obj34++;
										Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
										value = 0;
										num = unchecked((nint)null);
										continue;
									}
								}
								else
								{
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
									object obj37 = 0;
									_ = vector2.y;
									_ = vector2.y;
									Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
									value = 0;
									obj29 = 1;
								}
								obj34++;
								num = unchecked((nint)null);
								continue;
							}
							goto IL_0768;
						}
						obj31++;
						obj30 = obj31;
						continue;
					}
					goto IL_0768;
				}
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+28]");
				object obj38 = 0;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v821 @ rcx_v23+40]");
				((Dictionary<object, object>)0)[child] = value;
				goto IL_0719;
			}
			return null;
			IL_0768:
			return (Actor)(object)new IndexOutOfRangeException();
			IL_0719:
			Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v11 @ rsp+30]");
			return (Actor)0;
		}

		private unsafe void Apply(Actor a, float focus)
		{
			//IL_0249: Expected Obj, but got I4
			//IL_0252: Expected Obj, but got I4
			//IL_0260: Unknown result type (might be due to invalid IL or missing references)
			//IL_0265: Expected Obj, but got Unknown
			//IL_00c2: Expected VT, but got Ref
			//IL_018d: Expected VT, but got Ref
			//IL_0219: Expected VT, but got F4
			if (0f > focus || !(focus > 1f))
			{
			}
			object obj = 0;
			object obj2 = 0;
			float num = default;
			while (true)
			{
				Graphic[] graphics = a.graphics;
				if ((nint)obj2 < graphics.Length)
				{
					if (graphics[obj] != null)
					{
						Graphic[] graphics2 = a.graphics;
						graphics2[obj].color = (Color)(&num);
					}
					obj++;
					obj2 = obj;
					continue;
				}
				break;
			}
			if (a.rect != null)
			{
				if (0f > focus || !(focus > 1f))
				{
				}
				if (Zooms.TryGetValue(a.rect, out var _))
				{
				}
				Vector3 vector = default;
				a.rect.localScale = (Vector3)(&vector);
				Rect rect = a.rect.rect;
				bool flag = ((Dictionary<object, Vector2>)(object)Nudges).TryGetValue((object)a.rect, out Vector2 _);
				if (0f > focus || focus > 1f)
				{
				}
				float num2 = default;
				a.rect.anchoredPosition = (Vector2)num2;
			}
		}

		private void LoadNames()
		{
			//IL_0066: Expected Obj, but got I4
			//IL_006f: Expected Obj, but got I4
			//IL_0080: Expected Obj, but got I4
			//IL_0252: Unknown result type (might be due to invalid IL or missing references)
			//IL_0257: Expected Obj, but got Unknown
			//IL_0143: Expected Obj, but got I4
			//IL_0173: Expected Obj, but got I4
			//IL_0208: Unknown result type (might be due to invalid IL or missing references)
			//IL_020d: Expected Obj, but got Unknown
			//IL_01f5: Unknown result type (might be due to invalid IL or missing references)
			//IL_01fa: Expected Obj, but got Unknown
			Dictionary<string, string> nameToCast = new Dictionary<string, string>();
			_nameToCast = nameToCast;
			TextAsset textAsset = Resources.Load<TextAsset>("Localization/SpeakerNames");
			if (textAsset != null)
			{
				string text = textAsset.text;
				string[] array = text.Split('\n');
				object obj = 1;
				object obj2 = 1;
				string[] array2 = array;
				object obj3 = 1;
				while ((nint)obj3 < array2.Length)
				{
					string text2 = array2[obj2].Replace("\r", "");
					string[] array3 = text2.Split(',');
					if (array3.Length >= 2)
					{
						string text3 = array3[0].Trim();
						if (text3.Length != 0)
						{
							string value = array3[0].Trim();
							object obj4 = 1;
							while ((nint)obj4 < array3.Length)
							{
								string[] array4 = array3[obj4].Split('|');
								object obj5 = 0;
								while ((nint)obj5 < array4.Length)
								{
									string text4 = array4[obj5].Trim();
									if (text4.Length > 0)
									{
										string key = array4[obj5].Trim();
										((Dictionary<object, object>)(object)_nameToCast)[(object)key] = value;
									}
									obj5++;
								}
								obj4++;
							}
							obj2 = obj;
						}
					}
					obj2++;
					obj = obj2;
					array2 = array;
					obj3 = obj2;
				}
			}
			else
			{
				Debug.LogWarning("[SpeakerFocus] Resources/Localization/SpeakerNames.csv not found");
			}
		}

		public SpeakerFocus()
		{
			Dictionary<Transform, Actor> actors = new Dictionary<Transform, Actor>();
			_actors = actors;
		}

		static SpeakerFocus()
		{
			Dictionary<Transform, Vector2> nudges = new Dictionary<Transform, Vector2>();
			Nudges = nudges;
			Dictionary<Transform, float> zooms = new Dictionary<Transform, float>();
			Zooms = zooms;
		}
	}
}

using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;

namespace TMPro
{
	public class TMP_TextEventHandler : MonoBehaviour, IPointerEnterHandler, IEventSystemHandler, IPointerExitHandler
	{
		[Serializable]
		public class CharacterSelectionEvent : UnityEvent<char, int>
		{
		}

		[Serializable]
		public class SpriteSelectionEvent : UnityEvent<char, int>
		{
		}

		[Serializable]
		public class WordSelectionEvent : UnityEvent<string, int, int>
		{
		}

		[Serializable]
		public class LineSelectionEvent : UnityEvent<string, int, int>
		{
		}

		[Serializable]
		public class LinkSelectionEvent : UnityEvent<string, string, int>
		{
		}

		[SerializeField]
		public CharacterSelectionEvent m_OnCharacterSelection = new CharacterSelectionEvent();

		[SerializeField]
		public SpriteSelectionEvent m_OnSpriteSelection = new SpriteSelectionEvent();

		[SerializeField]
		public WordSelectionEvent m_OnWordSelection = new WordSelectionEvent();

		[SerializeField]
		public LineSelectionEvent m_OnLineSelection = new LineSelectionEvent();

		[SerializeField]
		public LinkSelectionEvent m_OnLinkSelection = new LinkSelectionEvent();

		private TMP_Text m_TextComponent;

		private Camera m_Camera;

		private Canvas m_Canvas;

		private int m_selectedLink = -1;

		private int m_lastCharIndex;

		private int m_lastWordIndex = -1;

		private int m_lastLineIndex;

		public CharacterSelectionEvent onCharacterSelection
		{
			get
			{
				return m_OnCharacterSelection;
			}
			set
			{
				m_OnCharacterSelection = value;
			}
		}

		public SpriteSelectionEvent onSpriteSelection
		{
			get
			{
				return m_OnSpriteSelection;
			}
			set
			{
				m_OnSpriteSelection = value;
			}
		}

		public WordSelectionEvent onWordSelection
		{
			get
			{
				return m_OnWordSelection;
			}
			set
			{
				m_OnWordSelection = value;
			}
		}

		public LineSelectionEvent onLineSelection
		{
			get
			{
				return m_OnLineSelection;
			}
			set
			{
				m_OnLineSelection = value;
			}
		}

		public LinkSelectionEvent onLinkSelection
		{
			get
			{
				return m_OnLinkSelection;
			}
			set
			{
				m_OnLinkSelection = value;
			}
		}

		private void Awake()
		{
			//IL_003f: Expected VT, but got Obj
			GameObject gameObject = base.gameObject;
			TMP_Text component = gameObject.GetComponent<TMP_Text>();
			m_TextComponent = component;
			Cpp2ILHelpers.NoteDecompilerIssue("Unknown call target operand: \"il2cpp_vm_object_is_inst\"");
			Type typeFromHandle = Type.GetTypeFromHandle((RuntimeTypeHandle)typeof(TextMeshProUGUI));
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180870BE0");
			object obj = default;
			Camera camera;
			if (obj == null)
			{
				camera = Camera.main;
			}
			else
			{
				GameObject gameObject2 = base.gameObject;
				Canvas componentInParent = gameObject2.GetComponentInParent<Canvas>();
				m_Canvas = componentInParent;
				if (!(m_Canvas != null))
				{
					return;
				}
				if (m_Canvas.renderMode == RenderMode.ScreenSpaceOverlay)
				{
					m_Camera = null;
					return;
				}
				camera = m_Canvas.worldCamera;
			}
			m_Camera = camera;
		}

		private unsafe void LateUpdate()
		{
			//IL_0008: Expected Obj, but got Ref
			//IL_0562: Expected VT, but got Ref
			//IL_058e: Expected VT, but got Ref
			//IL_0618: Expected VT, but got Ref
			//IL_066d: Expected VT, but got Ref
			//IL_06c2: Expected VT, but got Ref
			//IL_00cd: Expected Obj, but got I4
			//IL_0243: Expected Obj, but got I4
			//IL_024b: Unknown result type (might be due to invalid IL or missing references)
			//IL_0250: Expected Obj, but got Unknown
			//IL_01a6: Expected Obj, but got I4
			//IL_02eb: Expected Obj, but got I4
			//IL_02f3: Unknown result type (might be due to invalid IL or missing references)
			//IL_02f8: Expected Obj, but got Unknown
			//IL_031c: Expected Obj, but got I
			//IL_034c: Expected Obj, but got I
			//IL_0499: Expected Obj, but got I
			//IL_038c: Expected Obj, but got I
			//IL_0395: Expected Obj, but got I4
			//IL_014e: Expected Obj, but got I4
			//IL_0417: Unknown result type (might be due to invalid IL or missing references)
			//IL_041c: Expected Obj, but got Unknown
			//IL_0425: Unknown result type (might be due to invalid IL or missing references)
			//IL_042a: Expected Obj, but got Unknown
			//IL_0433: Unknown result type (might be due to invalid IL or missing references)
			//IL_0438: Expected Obj, but got Unknown
			object obj2 = default;
			object obj = (object)(&obj2);
			RectTransform rectTransform = m_TextComponent.rectTransform;
			_ = Input.mousePosition.x;
			float num = default;
			if (!TMP_TextUtilities.IsIntersectingRectTransform(rectTransform, (Vector3)(&num), m_Camera))
			{
				m_selectedLink = -1;
				m_lastWordIndex = -1;
				return;
			}
			_ = Input.mousePosition.x;
			int num2 = TMP_TextUtilities.FindIntersectingCharacter(m_TextComponent, (Vector3)(&num), m_Camera, visibleOnly: true);
			char arg;
			UnityEvent<char, int> unityEvent;
			if (num2 != -1 && num2 != m_lastCharIndex)
			{
				m_lastCharIndex = num2;
				TMP_TextInfo textInfo = m_TextComponent.textInfo;
				TMP_CharacterInfo[] characterInfo = textInfo.characterInfo;
				object obj3 = num2 * 376;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v781 @ rcx_v54+20+v133 @ rdx_v40 (TMPro.TMP_CharacterInfo[])]");
				if ((nint)0 != 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v781 @ rcx_v54+20+v133 @ rdx_v40 (TMPro.TMP_CharacterInfo[])]");
					if ((nint)0 == 1)
					{
						TMP_TextInfo textInfo2 = m_TextComponent.textInfo;
						TMP_CharacterInfo[] characterInfo2 = textInfo2.characterInfo;
						object obj4 = num2 * 376;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1067 @ rcx_v62+24+v135 @ rdx_v46 (TMPro.TMP_CharacterInfo[])]");
						arg = '\0';
						if (m_OnSpriteSelection != null)
						{
							unityEvent = m_OnSpriteSelection;
							goto IL_05ce;
						}
					}
				}
				else
				{
					TMP_TextInfo textInfo3 = m_TextComponent.textInfo;
					TMP_CharacterInfo[] characterInfo3 = textInfo3.characterInfo;
					object obj5 = num2 * 376;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1054 @ rcx_v57+24+v137 @ rdx_v44 (TMPro.TMP_CharacterInfo[])]");
					arg = '\0';
					if (m_OnCharacterSelection != null)
					{
						unityEvent = m_OnCharacterSelection;
						goto IL_05ce;
					}
				}
			}
			goto IL_01ca;
			IL_01ca:
			_ = Input.mousePosition.x;
			int num3 = TMP_TextUtilities.FindIntersectingWord(m_TextComponent, (Vector3)(&num), m_Camera);
			if (num3 != -1 && num3 != m_lastWordIndex)
			{
				m_lastWordIndex = num3;
				TMP_TextInfo textInfo4 = m_TextComponent.textInfo;
				TMP_WordInfo[] wordInfo = textInfo4.wordInfo;
				object obj6 = num3 * 2;
				object obj7 = num3 + obj6;
				TMP_WordInfo tMP_WordInfo = default;
				string word = tMP_WordInfo.GetWord();
				if (m_OnWordSelection != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180B26B50");
				}
			}
			_ = Input.mousePosition.x;
			int num4 = TMP_TextUtilities.FindIntersectingLine(m_TextComponent, (Vector3)(&num), m_Camera);
			if (num4 != -1 && num4 != m_lastLineIndex)
			{
				m_lastLineIndex = num4;
				TMP_TextInfo textInfo5 = m_TextComponent.textInfo;
				TMP_LineInfo[] lineInfo = textInfo5.lineInfo;
				object obj8 = num4 * 2;
				object obj9 = num4 + obj8;
				object obj10 = obj9 << 5;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1086 @ rcx_v33+20+v143 @ rdx_v25 (TMPro.TMP_LineInfo[])]");
				object obj11 = (nint)0 >> 32;
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1086 @ rcx_v33+30+v143 @ rdx_v25 (TMPro.TMP_LineInfo[])]");
				_ = 0;
				char[] array = new char[obj11];
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1086 @ rcx_v33+20+v143 @ rdx_v25 (TMPro.TMP_LineInfo[])]");
				object obj12 = (nint)0 >> 32;
				Cpp2ILHelpers.NoteDecompilerIssue("Not implemented instruction: \"psrldq xmm0,8\"");
				if ((nint)obj12 > 0)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1086 @ rcx_v33+20+v143 @ rdx_v25 (TMPro.TMP_LineInfo[])]");
					object obj13 = (nint)0 >> 32;
					object obj14 = 0;
					bool flag;
					do
					{
						TMP_TextInfo textInfo6 = m_TextComponent.textInfo;
						TMP_CharacterInfo[] characterInfo4 = textInfo6.characterInfo;
						if ((nint)obj14 >= characterInfo4.Length)
						{
							break;
						}
						TMP_TextInfo textInfo7 = m_TextComponent.textInfo;
						TMP_CharacterInfo[] characterInfo5 = textInfo7.characterInfo;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v4 @ rbp_v1-80]");
						object obj15 = 0 + obj14;
						object obj16 = obj15 * 376;
						object obj17 = obj14 + 1;
						object obj18 = obj14;
						Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1199 @ rax_v48+24+v147 @ rdx_v34 (TMPro.TMP_CharacterInfo[])]");
						array[obj18] = '\0';
						flag = System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj17) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj13);
						obj14 = obj17;
					}
					while (flag);
				}
				string text = ((string)null).CreateString(array);
				Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [v1086 @ rcx_v33+20+v143 @ rdx_v25 (TMPro.TMP_LineInfo[])]");
				object obj19 = (nint)0 >> 32;
				if (m_OnLineSelection != null)
				{
					Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180B26B50");
				}
			}
			_ = Input.mousePosition.x;
			int num5 = TMP_TextUtilities.FindIntersectingLink(m_TextComponent, (Vector3)(&num), m_Camera);
			if (num5 != -1 && num5 != m_selectedLink)
			{
				m_selectedLink = num5;
				TMP_TextInfo textInfo8 = m_TextComponent.textInfo;
				TMP_LinkInfo tMP_LinkInfo = default;
				string linkID = tMP_LinkInfo.GetLinkID();
				string linkText = tMP_LinkInfo.GetLinkText();
				if (m_OnLinkSelection != null)
				{
					((UnityEvent<object, object, int>)(object)m_OnLinkSelection).Invoke((object)linkID, (object)linkText, num5);
				}
			}
			return;
			IL_05ce:
			unityEvent.Invoke(arg, num2);
			goto IL_01ca;
		}

		public void OnPointerEnter(PointerEventData eventData)
		{
		}

		public void OnPointerExit(PointerEventData eventData)
		{
		}

		private void SendOnCharacterSelection(char character, int characterIndex)
		{
			if (m_OnCharacterSelection != null)
			{
				m_OnCharacterSelection.Invoke(character, characterIndex);
			}
		}

		private void SendOnSpriteSelection(char character, int characterIndex)
		{
			if (m_OnSpriteSelection != null)
			{
				m_OnSpriteSelection.Invoke(character, characterIndex);
			}
		}

		private void SendOnWordSelection(string word, int charIndex, int length)
		{
			if (m_OnWordSelection != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180B26B50");
			}
		}

		private void SendOnLineSelection(string line, int charIndex, int length)
		{
			if (m_OnLineSelection != null)
			{
				Cpp2ILHelpers.NoteDecompilerIssue("Method not found @180B26B50");
			}
		}

		private void SendOnLinkSelection(string linkID, string linkText, int linkIndex)
		{
			if (m_OnLinkSelection != null)
			{
				((UnityEvent<object, object, int>)(object)m_OnLinkSelection).Invoke((object)linkID, (object)linkText, linkIndex);
			}
		}
	}
}

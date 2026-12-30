using System;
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
		private CharacterSelectionEvent m_OnCharacterSelection = new CharacterSelectionEvent();

		[SerializeField]
		private SpriteSelectionEvent m_OnSpriteSelection = new SpriteSelectionEvent();

		[SerializeField]
		private WordSelectionEvent m_OnWordSelection = new WordSelectionEvent();

		[SerializeField]
		private LineSelectionEvent m_OnLineSelection = new LineSelectionEvent();

		[SerializeField]
		private LinkSelectionEvent m_OnLinkSelection = new LinkSelectionEvent();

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
			m_TextComponent = base.gameObject.GetComponent<TMP_Text>();
			if (m_TextComponent.GetType() == typeof(TextMeshProUGUI))
			{
				m_Canvas = base.gameObject.GetComponentInParent<Canvas>();
				if (m_Canvas != null)
				{
					if (m_Canvas.renderMode == RenderMode.ScreenSpaceOverlay)
					{
						m_Camera = null;
					}
					else
					{
						m_Camera = m_Canvas.worldCamera;
					}
					return;
				}
			}
			m_Camera = Camera.main;
		}

		private void LateUpdate()
		{
			RectTransform rectTransform = m_TextComponent.rectTransform;
			Vector3 mousePosition = Input.mousePosition;
			if (TMP_TextUtilities.IsIntersectingRectTransform(rectTransform, mousePosition, m_Camera))
			{
				int num = TMP_TextUtilities.FindIntersectingCharacter(m_TextComponent, Input.mousePosition, m_Camera, visibleOnly: true);
				if (num != -1 && num != m_lastCharIndex)
				{
					m_lastCharIndex = num;
					TMP_TextElementType elementType = m_TextComponent.textInfo.characterInfo[num].elementType;
					if (elementType == TMP_TextElementType.Character)
					{
						SendOnCharacterSelection(m_TextComponent.textInfo.characterInfo[num].character, num);
					}
					else if (elementType == TMP_TextElementType.Sprite)
					{
						SendOnSpriteSelection(m_TextComponent.textInfo.characterInfo[num].character, num);
					}
				}
				int num2 = TMP_TextUtilities.FindIntersectingWord(m_TextComponent, Input.mousePosition, m_Camera);
				if (num2 != -1 && num2 != m_lastWordIndex)
				{
					m_lastWordIndex = num2;
					TMP_WordInfo tMP_WordInfo = m_TextComponent.textInfo.wordInfo[num2];
					SendOnWordSelection(tMP_WordInfo.GetWord(), tMP_WordInfo.firstCharacterIndex, tMP_WordInfo.characterCount);
				}
				int num3 = TMP_TextUtilities.FindIntersectingLine(m_TextComponent, Input.mousePosition, m_Camera);
				if (num3 != -1 && num3 != m_lastLineIndex)
				{
					m_lastLineIndex = num3;
					TMP_LineInfo tMP_LineInfo = m_TextComponent.textInfo.lineInfo[num3];
					char[] array = new char[tMP_LineInfo.characterCount];
					for (int i = 0; i < tMP_LineInfo.characterCount; i++)
					{
						int num4 = tMP_LineInfo.firstCharacterIndex + i;
						array[i] = m_TextComponent.textInfo.characterInfo[num4].character;
					}
					SendOnLineSelection(new string(array), tMP_LineInfo.firstCharacterIndex, tMP_LineInfo.characterCount);
				}
				int num5 = TMP_TextUtilities.FindIntersectingLink(m_TextComponent, Input.mousePosition, m_Camera);
				if (num5 != -1 && num5 != m_selectedLink)
				{
					m_selectedLink = num5;
					TMP_LinkInfo tMP_LinkInfo = m_TextComponent.textInfo.linkInfo[num5];
					SendOnLinkSelection(tMP_LinkInfo.GetLinkID(), tMP_LinkInfo.GetLinkText(), num5);
				}
			}
			else
			{
				m_selectedLink = -1;
				m_lastWordIndex = -1;
			}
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
				m_OnWordSelection.Invoke(word, charIndex, length);
			}
		}

		private void SendOnLineSelection(string line, int charIndex, int length)
		{
			if (m_OnLineSelection != null)
			{
				m_OnLineSelection.Invoke(line, charIndex, length);
			}
		}

		private void SendOnLinkSelection(string linkID, string linkText, int linkIndex)
		{
			if (m_OnLinkSelection != null)
			{
				m_OnLinkSelection.Invoke(linkID, linkText, linkIndex);
			}
		}
	}
}

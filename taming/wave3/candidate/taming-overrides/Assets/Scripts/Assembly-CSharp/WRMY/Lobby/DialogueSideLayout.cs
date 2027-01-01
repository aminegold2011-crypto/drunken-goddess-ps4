using UnityEngine;

namespace WRMY.Lobby
{
	public class DialogueSideLayout : MonoBehaviour
	{
		public const float DefaultBoxShift = 170f;

		private static readonly string[] Parts = new string[4] { "ArinBox", "NormalBox", "NarrationBox", "NameText" };

		private RectTransform[] _parts;

		private Vector2[] _basePos;

		private RectTransform _text;

		private float _textBaseX;

		private GameObject _guide;

		private bool _guideWasOn;

		private float _shift;

		private bool _active;

		public static void Begin(Transform dialogueRoot, float boxShiftX = 170f)
		{
			if (dialogueRoot != null)
			{
				DialogueSideLayout component = dialogueRoot.GetComponent<DialogueSideLayout>();
				if (component == null)
				{
					component = dialogueRoot.gameObject.AddComponent<DialogueSideLayout>();
				}
				component.Setup(dialogueRoot, boxShiftX);
			}
		}

		public static void End(Transform dialogueRoot)
		{
			DialogueSideLayout component = ((dialogueRoot != null) ? dialogueRoot.GetComponent<DialogueSideLayout>() : null);
			if (component != null)
			{
				component.Restore();
				Object.Destroy(component);
			}
		}

		private void Setup(Transform root, float shift)
		{
			_shift = shift;
			if (_active)
			{
				return;
			}
			_active = true;
			_parts = new RectTransform[Parts.Length];
			_basePos = new Vector2[Parts.Length];
			for (int i = 0; i < Parts.Length; i++)
			{
				_parts[i] = root.Find(Parts[i]) as RectTransform;
				if (_parts[i] != null)
				{
					_basePos[i] = _parts[i].anchoredPosition;
				}
			}
			_text = root.Find("DialogueText") as RectTransform;
			if (_text != null)
			{
				_textBaseX = _text.anchoredPosition.x;
			}
			Transform parent = root.parent;
			Transform transform = ((parent != null) ? parent.Find("DialogueBlocker/Key_setsumei") : null);
			_guide = ((transform != null) ? transform.gameObject : null);
			if (_guide != null)
			{
				_guideWasOn = _guide.activeSelf;
				_guide.SetActive(false);
			}
			Apply();
		}

		private void LateUpdate()
		{
			if (_active)
			{
				Apply();
			}
		}

		private void Apply()
		{
			for (int i = 0; i < _parts.Length; i++)
			{
				if (_parts[i] != null)
				{
					Vector2 basePos = _basePos[i];
					_parts[i].anchoredPosition = new Vector2(basePos.x + _shift, basePos.y);
				}
			}
			if (_text != null)
			{
				Vector2 anchoredPosition = _text.anchoredPosition;
				_text.anchoredPosition = new Vector2(_textBaseX + _shift, anchoredPosition.y);
			}
		}

		private void Restore()
		{
			if (!_active)
			{
				return;
			}
			_active = false;
			for (int i = 0; i < _parts.Length; i++)
			{
				if (_parts[i] != null)
				{
					_parts[i].anchoredPosition = _basePos[i];
				}
			}
			if (_text != null)
			{
				Vector2 anchoredPosition = _text.anchoredPosition;
				_text.anchoredPosition = new Vector2(_textBaseX, anchoredPosition.y);
			}
			if (_guide != null)
			{
				_guide.SetActive(_guideWasOn);
			}
		}
	}
}

using System;
using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	[RequireComponent(typeof(Text))]
	public class FitOneLine : MonoBehaviour
	{
		public int minSize = 14;

		private Text _text;

		private int _baseSize = -1;

		private string _lastText;

		private float _lastWidth = -1f;

		private Font _lastFont;

		public static FitOneLine Add(Text t, int minSize = 14)
		{
			if (t != null)
			{
				FitOneLine fitOneLine = t.GetComponent<FitOneLine>();
				if (fitOneLine == null)
				{
					fitOneLine = t.gameObject.AddComponent<FitOneLine>();
				}
				fitOneLine.minSize = minSize;
				return fitOneLine;
			}
			return null;
		}

		private void LateUpdate()
		{
			if (_text == null)
			{
				_text = GetComponent<Text>();
			}
			if (_baseSize < 0)
			{
				_baseSize = (_text.resizeTextForBestFit ? _text.resizeTextMaxSize : _text.fontSize);
				_text.resizeTextForBestFit = false;
				_text.horizontalOverflow = HorizontalWrapMode.Overflow;
			}
			float width = _text.rectTransform.rect.width;
			string text = _text.text;
			if (text == _lastText)
			{
				Font font = _text.font;
				if (font == _lastFont)
				{
					float num = _lastWidth - width;
					float num2 = Mathf.Max(Mathf.Abs(_lastWidth), Mathf.Abs(width)) * 1E-06f;
					num2 = Mathf.Max(num2, Mathf.Epsilon * 8f);
					if (num2 > Mathf.Abs(num))
					{
						return;
					}
				}
			}
			_lastText = _text.text;
			_lastFont = _text.font;
			_lastWidth = width;
			_text.fontSize = _baseSize;
			float preferredWidth = _text.preferredWidth;
			if (width > 0f && preferredWidth > width)
			{
				double newSize = Math.Floor((float)_baseSize * width / preferredWidth);
				_text.fontSize = (int)((double)minSize > newSize ? minSize : newSize);
			}
		}
	}
}

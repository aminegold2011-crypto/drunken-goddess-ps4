using System;
using System.Runtime.CompilerServices;
using Cpp2ILInjected;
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
				if ((object)t != null)
				{
					FitOneLine component = t.GetComponent<FitOneLine>();
					bool flag = component == null;
					bool flag2 = !flag;
					FitOneLine fitOneLine = component;
					if (!flag2)
					{
						GameObject gameObject = t.gameObject;
						if ((object)gameObject == null)
						{
							goto IL_00d7;
						}
						FitOneLine fitOneLine2 = gameObject.AddComponent<FitOneLine>();
						fitOneLine = fitOneLine2;
					}
					if ((object)fitOneLine != null)
					{
						fitOneLine.minSize = minSize;
						return fitOneLine;
					}
				}
				goto IL_00d7;
			}
			return null;
			IL_00d7:
			return (FitOneLine)(object)new NullReferenceException();
		}

		private void LateUpdate()
		{
			//IL_030e: Unknown result type (might be due to invalid IL or missing references)
			//IL_0313: Expected Obj, but got Unknown
			//IL_0323: Unknown result type (might be due to invalid IL or missing references)
			//IL_0328: Expected Obj, but got Unknown
			//IL_038c: Unknown result type (might be due to invalid IL or missing references)
			//IL_0391: Expected Obj, but got Unknown
			//IL_034f: Invalid comparison between F4 and Obj
			//IL_0282: Expected F8, but got I4
			//IL_0377: Expected I4, but got F8
			if (_text == null)
			{
				Text component = GetComponent<Text>();
				_text = component;
			}
			if (_baseSize < 0)
			{
				int baseSize = ((!_text.resizeTextForBestFit) ? _text.fontSize : _text.resizeTextMaxSize);
				_baseSize = baseSize;
				_text.resizeTextForBestFit = false;
				_text.horizontalOverflow = HorizontalWrapMode.Overflow;
			}
			RectTransform rectTransform = _text.rectTransform;
			float num = rectTransform.rect.xMin;
			string text = _text.text;
			float num3 = default;
			if (text == _lastText)
			{
				Font font = _text.font;
				if (font == _lastFont)
				{
					float num2 = _lastWidth - num3;
					float lastWidth = _lastWidth;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
					object obj = lastWidth & 0;
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
					object obj2 = num3 & 0;
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj2) < System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj))
					{
						obj2 = obj;
					}
					Cpp2ILHelpers.NoteDecompilerIssue("Unmanaged memory load: [181F44CD0]");
					object obj3 = num2 & 0;
					num = Mathf.Epsilon * 8f;
					float num4 = (float)obj2 * 1E-06f;
					if (num4 < num)
					{
						num4 = num;
					}
					if (System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref (object)num4) > System.Runtime.CompilerServices.Unsafe.As<object, UIntPtr>(ref obj3))
					{
						return;
					}
				}
			}
			string text2 = _text.text;
			_lastText = text2;
			Font font2 = _text.font;
			_lastFont = font2;
			_lastWidth = num3;
			_text.fontSize = _baseSize;
			Text text3 = _text;
			float preferredWidth = text3.preferredWidth;
			if (num3 > 0f && num > num3)
			{
				double num5 = minSize;
				float num6 = (float)_baseSize * num3;
				float num7 = num6 / num;
				double num8 = Math.Floor(num7);
				if (!((double)minSize > num8))
				{
					num5 = num8;
				}
				_text.fontSize = (int)num5;
			}
		}

		public FitOneLine()
		{
			//IL_001a: Expected I4, but got I8
		}
	}
}

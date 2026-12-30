using System;
using LockerMiniGame;
using UnityEngine;
using UnityEngine.UI;

namespace WRMY.Lobby
{
	[RequireComponent(typeof(Text))]
	public class UITextLabel : MonoBehaviour
	{
		public string key;

		public bool oneLine = true;

		private Text _text;

		private void Awake()
		{
			Text component = GetComponent<Text>();
			_text = component;
			if (oneLine)
			{
				FitOneLine fitOneLine = FitOneLine.Add(_text, 16);
			}
		}

		private void OnEnable()
		{
			Action value = Refresh;
			DataManager.OnLanguageChanged += value;
			if (_text != null && !string.IsNullOrEmpty(key))
			{
				string text = UIText.Get(key);
				_text.text = text;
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
			}
		}

		private void OnDisable()
		{
			Action value = Refresh;
			DataManager.OnLanguageChanged -= value;
		}

		public void Refresh()
		{
			if (_text != null && !string.IsNullOrEmpty(key))
			{
				string text = UIText.Get(key);
				_text.text = text;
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
			}
		}
	}
}

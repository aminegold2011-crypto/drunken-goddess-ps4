using UnityEngine;
using UnityEngine.UI;

namespace LockerMiniGame
{
	[RequireComponent(typeof(Text))]
	public class LockerText : MonoBehaviour
	{
		public string key;

		private void OnEnable()
		{
			Text component = GetComponent<Text>();
			if (!string.IsNullOrEmpty(key))
			{
				string text = LockerTexts.Get(key);
				component.text = text;
			}
			if (component != null)
			{
				Font currentFont = LanguageManager.GetCurrentFont();
				if (currentFont != null)
				{
					component.font = currentFont;
				}
			}
		}

		public void Refresh()
		{
			Text component = GetComponent<Text>();
			if (!string.IsNullOrEmpty(key))
			{
				string text = LockerTexts.Get(key);
				component.text = text;
			}
			if (component != null)
			{
				Font currentFont = LanguageManager.GetCurrentFont();
				if (currentFont != null)
				{
					component.font = currentFont;
				}
			}
		}
	}
}

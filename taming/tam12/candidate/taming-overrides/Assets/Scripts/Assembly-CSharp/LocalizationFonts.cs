using UnityEngine;

[CreateAssetMenu(fileName = "LocalizationFonts", menuName = "Massage/Localization Fonts")]
public class LocalizationFonts : ScriptableObject
{
	[Tooltip("0: Japanese, 1: English, 2: Korean, 3: Chinese Traditional, 4: Chinese Simplified")]
	public Font[] fonts = new Font[5];
}

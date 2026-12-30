using TMPro;
using UnityEngine;

public class DropdownSample : MonoBehaviour
{
	[SerializeField]
	private TextMeshProUGUI text;

	[SerializeField]
	private TMP_Dropdown dropdownWithoutPlaceholder;

	[SerializeField]
	private TMP_Dropdown dropdownWithPlaceholder;

	public void OnButtonClick()
	{
		if (dropdownWithPlaceholder.value > -1)
		{
			string text = dropdownWithoutPlaceholder.value.ToString();
			string text2 = dropdownWithPlaceholder.value.ToString();
			this.text.text = "Selected values:\n" + text + " - " + text2;
		}
		else
		{
			this.text.text = "Error: Please make a selection";
		}
	}
}

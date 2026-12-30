using Cpp2ILInjected;
using UnityEngine;
using WRMY.Lobby;

public class PCManager : MonoBehaviour
{
	[Header("Icons")]
	[SerializeField]
	private GameObject icon_M_X;

	[SerializeField]
	private GameObject icon_M_O;

	[SerializeField]
	private GameObject icon_S_X;

	[SerializeField]
	private GameObject icon_S_O;

	[SerializeField]
	private GameObject icon_H1_X;

	[SerializeField]
	private GameObject icon_H1_O;

	[SerializeField]
	private GameObject icon_H2_X;

	[SerializeField]
	private GameObject icon_H2_O;

	private void Start()
	{
		UpdateIcons();
	}

	public void UpdateIcons()
	{
		icon_M_O.SetActive(value: true);
		icon_M_X.SetActive(value: false);
		bool flag = EroUnlocks.IsUnlocked("ero_secret");
		icon_S_O.SetActive(flag);
		bool active = (byte)((flag ? 1u : 0u) ^ 1u) != 0;
		icon_S_X.SetActive(active);
		icon_H1_O.SetActive(value: true);
		icon_H1_X.SetActive(value: false);
		bool flag2;
		if (!EroUnlocks.IsUnlocked("h_status2"))
		{
			flag2 = false;
		}
		else if (!DataManager.IsDemo)
		{
			flag2 = true;
		}
		else
		{
			Cpp2ILHelpers.NoteDecompilerIssue("Method not found @1804EC260");
			bool flag3 = default;
			flag2 = flag3;
		}
		icon_H2_O.SetActive(flag2);
		bool active2 = (byte)((flag2 ? 1u : 0u) ^ 1u) != 0;
		icon_H2_X.SetActive(active2);
	}
}

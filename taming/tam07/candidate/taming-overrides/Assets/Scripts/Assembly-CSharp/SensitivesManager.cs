using UnityEngine;
using UnityEngine.UI;

public class SensitivesManager : MonoBehaviour
{
	[Header("Related Objects")]
	public GameObject textKR;

	public GameObject textEN;

	public GameObject textJP;

	public GameObject textTW;

	public GameObject textCN;

	[Header("Global Texts")]
	public Text boobs;

	public Text nipples;

	public Text pussy;

	public Text clitoris;

	public Text butt;

	public Text anal;

	public Text s;

	public Text m;

	public Text TOS;

	public void UpdateSensitive()
	{
		int num = PlayerPrefs.GetInt("Language", 1);
		textJP.SetActive(num == 0);
		textEN.SetActive(num == 1);
		textKR.SetActive(num == 2);
		textTW.SetActive(num == 3);
		textCN.SetActive(num == 4);
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		boobs.text = $"{nowPlayer.boobsS}%";
		nowPlayer = DataManager.instance.nowPlayer;
		nipples.text = $"{nowPlayer.nipplesS}%";
		nowPlayer = DataManager.instance.nowPlayer;
		pussy.text = $"{nowPlayer.pussyS}%";
		nowPlayer = DataManager.instance.nowPlayer;
		clitoris.text = $"{nowPlayer.clitorisS}%";
		nowPlayer = DataManager.instance.nowPlayer;
		butt.text = $"{nowPlayer.buttS}%";
		nowPlayer = DataManager.instance.nowPlayer;
		anal.text = $"{nowPlayer.analS}%";
		nowPlayer = DataManager.instance.nowPlayer;
		s.text = $"{nowPlayer.s}%";
		nowPlayer = DataManager.instance.nowPlayer;
		m.text = $"{100f - nowPlayer.s}%";
	}
}

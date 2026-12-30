using UnityEngine;
using UnityEngine.UI;

public class MeasureManager : MonoBehaviour
{
	[Header("textBG Sprite")]
	public Image leftTextBG;

	public Sprite leftTextBG_global;

	public Sprite leftTextBG_EN;

	public Image rightTextBG;

	public Sprite rightTextBG_global;

	public Sprite rightTextBG_EN;

	[Header("Related Objects")]
	public GameObject L_textKR;

	public GameObject L_textEN;

	public GameObject L_textJP;

	public GameObject L_textTW;

	public GameObject L_textCN;

	public GameObject R_textKR;

	public GameObject R_textEN;

	public GameObject R_textJP;

	public GameObject R_textTW;

	public GameObject R_textCN;

	[Header("Global Texts")]
	public Text LB_AD;

	public Text LB_ND;

	public Text LB_normal;

	public Text LB_aroused;

	public Text RB_AD;

	public Text RB_ND;

	public Text RB_normal;

	public Text RB_aroused;

	public Text A_diameter;

	public Text P_ED;

	public Text P_ID;

	public Text P_normal;

	public Text p_aroused;

	public void UpdateMeasure()
	{
		if (L_textJP == null || L_textEN == null || L_textKR == null || L_textTW == null || L_textCN == null || R_textJP == null || R_textEN == null || R_textKR == null || R_textTW == null || R_textCN == null || leftTextBG == null || rightTextBG == null || LB_AD == null || LB_ND == null || LB_normal == null || LB_aroused == null || RB_AD == null || RB_ND == null || RB_normal == null || RB_aroused == null || A_diameter == null || P_ED == null || P_ID == null || P_normal == null || p_aroused == null)
		{
			return;
		}
		int language = PlayerPrefs.GetInt("Language", 1);
		L_textJP.SetActive(language == 0);
		L_textEN.SetActive(language == 1);
		L_textKR.SetActive(language == 2);
		L_textTW.SetActive(language == 3);
		L_textCN.SetActive(language == 4);
		R_textJP.SetActive(language == 0);
		R_textEN.SetActive(language == 1);
		R_textKR.SetActive(language == 2);
		R_textTW.SetActive(language == 3);
		R_textCN.SetActive(language == 4);
		float x;
		float y;
		float y2;
		if (language != 1)
		{
			leftTextBG.sprite = leftTextBG_global;
			rightTextBG.sprite = rightTextBG_global;
			SetTextPosition(LB_AD, 626f, 298f);
			SetTextPosition(LB_ND, 626f, 257f);
			SetTextPosition(LB_normal, 543f, 178f);
			SetTextPosition(LB_aroused, 694f, 178f);
			SetTextPosition(RB_AD, 626f, 298f);
			SetTextPosition(RB_ND, 626f, 257f);
			SetTextPosition(RB_normal, 543f, 178f);
			SetTextPosition(RB_aroused, 694f, 178f);
			SetTextPosition(A_diameter, -281f, 256f);
			SetTextPosition(P_ED, -271f, -32f);
			SetTextPosition(P_ID, -271f, -72f);
			x = -340f;
			y = -202f;
			y2 = -162f;
		}
		else
		{
			leftTextBG.sprite = leftTextBG_EN;
			rightTextBG.sprite = rightTextBG_EN;
			SetTextPosition(LB_AD, 725f, 295f);
			SetTextPosition(LB_ND, 725f, 254f);
			SetTextPosition(LB_normal, 595f, 178f);
			SetTextPosition(LB_aroused, 595f, 148f);
			SetTextPosition(RB_AD, 725f, 295f);
			SetTextPosition(RB_ND, 725f, 254f);
			SetTextPosition(RB_normal, 595f, 178f);
			SetTextPosition(RB_aroused, 595f, 148f);
			SetTextPosition(A_diameter, -259f, 254f);
			SetTextPosition(P_ED, -399f, -53f);
			SetTextPosition(P_ID, -399f, -132f);
			x = -290f;
			y = -252f;
			y2 = -213f;
		}
		SetTextPosition(P_normal, x, y2);
		SetTextPosition(p_aroused, x, y);
		leftTextBG.SetNativeSize();
		rightTextBG.SetNativeSize();
		PlayerData nowPlayer = DataManager.instance.nowPlayer;
		LB_AD.text = (nowPlayer.leftBoobAD ? "37mm" : "??mm");
		LB_ND.text = (nowPlayer.leftBoobND ? "13mm" : "??mm");
		LB_normal.text = (nowPlayer.leftBoobNPN ? "4mm" : "??mm");
		LB_aroused.text = (nowPlayer.leftBoobNPA ? "7mm" : "??mm");
		RB_AD.text = (nowPlayer.rightBoobAD ? "35mm" : "??mm");
		RB_ND.text = (nowPlayer.rightBoobND ? "12mm" : "??mm");
		RB_normal.text = (nowPlayer.rightBoobNPN ? "4mm" : "??mm");
		RB_aroused.text = (nowPlayer.rightBoobNPA ? "7mm" : "??mm");
		A_diameter.text = (nowPlayer.analD ? "24mm" : "??mm");
		P_ED.text = (nowPlayer.pussyED ? "14mm" : "??mm");
		P_ID.text = (nowPlayer.pussyID ? "25mm" : "??mm");
		P_normal.text = (nowPlayer.pussyDN ? "11.5cm" : "??cm");
		p_aroused.text = (nowPlayer.pussyDA ? "13.2cm" : "??cm");
	}

	private void SetTextPosition(Text text, float x, float y)
	{
		if (text != null)
		{
			RectTransform component = text.GetComponent<RectTransform>();
			component.anchoredPosition = new Vector2(x, y);
		}
	}
}

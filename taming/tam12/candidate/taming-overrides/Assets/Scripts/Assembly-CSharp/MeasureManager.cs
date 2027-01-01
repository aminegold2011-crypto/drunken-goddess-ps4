using Cpp2ILInjected;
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
		//IL_03b4: Expected Obj, but got I4
		//IL_03e5: Expected Obj, but got I4
		//IL_0416: Expected Obj, but got I4
		//IL_0447: Expected Obj, but got I4
		//IL_049b: Expected Obj, but got I4
		//IL_04cc: Expected Obj, but got I4
		//IL_04fd: Expected Obj, but got I4
		//IL_052e: Expected Obj, but got I4
		//IL_0c05: Expected Obj, but got I4
		//IL_0c1f: Expected Obj, but got I
		if (L_textJP != null && L_textEN != null && L_textKR != null && L_textTW != null && L_textCN != null && R_textJP != null && R_textEN != null && R_textKR != null && R_textTW != null && R_textCN != null && leftTextBG != null && rightTextBG != null && LB_AD != null && LB_ND != null && LB_normal != null && LB_aroused != null && RB_AD != null && RB_ND != null && RB_normal != null && RB_aroused != null && A_diameter != null && P_ED != null && P_ID != null && P_normal != null && p_aroused != null)
		{
			int num = PlayerPrefs.GetInt("Language", 1);
			bool active = num == 0;
			L_textJP.SetActive(active);
			bool active2 = num == 1;
			L_textEN.SetActive(active2);
			bool active3 = num == 2;
			L_textKR.SetActive(active3);
			bool active4 = num == 3;
			L_textTW.SetActive(active4);
			bool active5 = num == 4;
			L_textCN.SetActive(active5);
			bool active6 = num == 0;
			R_textJP.SetActive(active6);
			bool active7 = num == 1;
			R_textEN.SetActive(active7);
			bool active8 = num == 2;
			R_textKR.SetActive(active8);
			bool active9 = num == 3;
			R_textTW.SetActive(active9);
			bool active10 = num == 4;
			R_textCN.SetActive(active10);
			float x;
			float y;
			float y2;
			if (num != 1)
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
			// Cpp2IL lost the ldfld for P_normal before SetTextPosition(Text, float, float);
			// the paired P_normal/p_aroused positions confirm the missing text is P_normal.
			SetTextPosition(P_normal, x, y2);
			SetTextPosition(p_aroused, x, y);
			leftTextBG.SetNativeSize();
			rightTextBG.SetNativeSize();
			DataManager instance = DataManager.instance;
			PlayerData nowPlayer = instance.nowPlayer;
			bool flag = !nowPlayer.leftBoobAD;
			string text = "??mm";
			if (!flag)
			{
				text = "37mm";
			}
			LB_AD.text = text;
			bool flag2 = !nowPlayer.leftBoobND;
			string text2 = "??mm";
			if (!flag2)
			{
				text2 = "13mm";
			}
			LB_ND.text = text2;
			bool flag3 = !nowPlayer.leftBoobNPN;
			string text3 = "??mm";
			if (!flag3)
			{
				text3 = "4mm";
			}
			LB_normal.text = text3;
			bool flag4 = !nowPlayer.leftBoobNPA;
			string text4 = "??mm";
			if (!flag4)
			{
				text4 = "7mm";
			}
			LB_aroused.text = text4;
			bool flag5 = !nowPlayer.rightBoobAD;
			string text5 = "??mm";
			if (!flag5)
			{
				text5 = "35mm";
			}
			RB_AD.text = text5;
			bool flag6 = !nowPlayer.rightBoobND;
			string text6 = "??mm";
			if (!flag6)
			{
				text6 = "12mm";
			}
			RB_ND.text = text6;
			bool flag7 = !nowPlayer.rightBoobNPN;
			string text7 = "??mm";
			if (!flag7)
			{
				text7 = "4mm";
			}
			RB_normal.text = text7;
			bool flag8 = !nowPlayer.rightBoobNPA;
			string text8 = "??mm";
			if (!flag8)
			{
				text8 = "7mm";
			}
			RB_aroused.text = text8;
			bool flag9 = !nowPlayer.analD;
			string text9 = "??mm";
			if (!flag9)
			{
				text9 = "24mm";
			}
			A_diameter.text = text9;
			bool flag10 = !nowPlayer.pussyED;
			string text10 = "??mm";
			if (!flag10)
			{
				text10 = "14mm";
			}
			P_ED.text = text10;
			bool flag11 = !nowPlayer.pussyID;
			string text11 = "??mm";
			if (!flag11)
			{
				text11 = "25mm";
			}
			P_ID.text = text11;
			bool flag12 = !nowPlayer.pussyDN;
			string text12 = "??cm";
			if (!flag12)
			{
				text12 = "11.5cm";
			}
			P_normal.text = text12;
			bool flag13 = !nowPlayer.pussyDA;
			string text13 = "??cm";
			if (!flag13)
			{
				text13 = "13.2cm";
			}
			p_aroused.text = text13;
		}
	}

	private void SetTextPosition(Text text, float x, float y)
	{
		if (text != null)
		{
			RectTransform component = text.GetComponent<RectTransform>();
			Vector2 anchoredPosition = default;
			component.anchoredPosition = anchoredPosition;
		}
	}
}

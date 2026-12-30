using System;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

public class ChatController : MonoBehaviour
{
	public TMP_InputField ChatInputField;

	public TMP_Text ChatDisplayOutput;

	public Scrollbar ChatScrollbar;

	private void OnEnable()
	{
		ChatInputField.onSubmit.AddListener(AddToChatOutput);
	}

	private void OnDisable()
	{
		ChatInputField.onSubmit.RemoveListener(AddToChatOutput);
	}

	private void AddToChatOutput(string newText)
	{
		ChatInputField.text = string.Empty;
		DateTime now = DateTime.Now;
		string text2 = now.Hour.ToString("d2");
		string text3 = now.Minute.ToString("d2");
		string text4 = now.Second.ToString("d2");
		string text5 = "[<#FFFF80>" + text2 + ":" + text3 + ":" + text4 + "</color>] " + newText;
		if (ChatDisplayOutput != null)
		{
			string text6 = ChatDisplayOutput.text;
			if (text6 != "")
			{
				string text7 = ChatDisplayOutput.text;
				string text8 = text7 + "\n" + text5;
				ChatDisplayOutput.text = text8;
			}
			else
			{
				ChatDisplayOutput.text = text5;
			}
		}
		ChatInputField.ActivateInputField();
		ChatScrollbar.value = 0f;
	}
}

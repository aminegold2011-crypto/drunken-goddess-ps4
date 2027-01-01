using System;
using UnityEngine;
using UnityEngine.UI;

[Serializable]
public class LockerData
{
	public string lockerID;

	public Image lockerImage;

	public Button lockerButton;

	public LockerType lockerType;

	public bool canOpen;

	public Sprite closedSprite;

	public Sprite openSprite;
}

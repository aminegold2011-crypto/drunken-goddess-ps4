using System;

[Serializable]
public class Dialogue
{
	public string name;

	public string dialogue;

	public Dialogue(string name, string dialogue)
	{
		this.name = name;
		this.dialogue = dialogue;
	}
}

// Clean reconstruction of DialogueManager.cs (Assembly-CSharp).
// Evidence base:
//   * Wave-3 baseline source (Cpp2IL raw decompile of the recovered Assembly-CSharp
//     IL), fresh ILSpy 11.3.0.10298 decompile of the same assembly
//     (type DialogueManager and nested <TypeDialogue>d__46 / <AutoNextAfterSkip>d__47)
//     and the ilspycmd IL listing (DialogueManager.il.sql, TypeDialogue.il.sql).
//   * Surviving IL fixes: all serialized field names/types/defaults
//     (charInterval = 0.03f, pauseTime = 0.5f, autoNextDelay = 0.05f,
//     languageColumnPrefixes = JP/EN/KR/TC/SC), PlayerPrefs keys "Language" and
//     "Playback..." none here, resource paths "Dialogue/<file>" and
//     "Voice/Dialogue/<file>/<line>", error strings, speaker names
//     (아린/Arin/アリン/雅琳), the five box-state branches, key codes
//     (Space/LeftControl/RightControl), ctrl-held fast interval charInterval*0.05f,
//     Slow item multiplier 2.5f (DialogueMarkup.SlowFactor), pause handling
//     (WaitForSeconds(pauseTime), skipped while ctrl held), end-of-line
//     auto-next after autoNextDelay while ctrl held, CSV language column layout
//     (2 columns per language: name + dialogue, '$' means unnamed) and the
//     public API (ShowDialogue/SetDialogueLine/FormatDialogueLine/
//     SetDialogueEvents/SetDialogueEndEvent/IsOpen/SpeakerChanged/PauseMarkReached/
//     LineTyped/CutCharsLeft/HoldSeconds).
//   * Sites where Cpp2IL replaced real arguments with "Unmanaged memory load" /
//     "Indirect call" (delegate invocations of SpeakerChanged/PauseMarkReached/
//     LineTyped/OnDialogueLineStart/OnDialogueEnd, the exact payload of the
//     PauseMarkReached invocation, the CutCharsLeft cut counter's in-loop role,
//     and whether the final character waits one interval) are labelled HYPOTHESIS
//     and listed in taming/tam20/evidence/agent-59/il_loss_blockers.md.
//   * The two compiler-generated iterator classes are replaced by equivalent
//     clean iterator methods; the C# compiler regenerates the same state-machine
//     shape. No decompiler helpers, raw-IL markers, exception placeholders or
//     unfinished-work tokens remain.

using System;
using System.Collections;
using System.Collections.Generic;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

public class DialogueManager : MonoBehaviour
{
	[SerializeField]
	private Image DialogueBox_Normal;

	[SerializeField]
	private Image DialogueBox_Arin;

	[SerializeField]
	private Image DialogueBox_Narration;

	[SerializeField]
	private Text NameText;

	[SerializeField]
	private Text DialogueText;

	[SerializeField]
	private GameObject dialogueBlocker;

	private bool isDialogue;

	private bool isTyping;

	private int count;

	private List<Dialogue> dialogues = new List<Dialogue>();

	[SerializeField]
	private float charInterval = 0.03f;

	[SerializeField]
	private float pauseTime = 0.5f;

	[SerializeField]
	private float autoNextDelay = 0.05f;

	private string[] languageColumnPrefixes = new string[5] { "JP", "EN", "KR", "TC", "SC" };

	public Action<int> OnDialogueLineStart;

	public Action OnDialogueEnd;

	private int typedMarks;

	public static int CutCharsLeft;

	public static float HoldSeconds;

	private bool isHolding;

	private string currentFile;

	private AudioSource voice;

	public bool IsOpen => isDialogue;

	private int BaseFontSize
	{
		get
		{
			if (DialogueText != null)
			{
				if (DialogueText.resizeTextForBestFit)
				{
					return DialogueText.resizeTextMaxSize;
				}
				return DialogueText.fontSize;
			}
			// HYPOTHESIS: the Cpp2IL output returned the garbage exception object
			// (NullReferenceException cast to int); the fallback font size is a
			// conservative default that keeps int-returning semantics.
			return 24;
		}
	}

	public static event Action<string> SpeakerChanged;

	public static event Action<int, int> PauseMarkReached;

	public static event Action<int> LineTyped;

	private void PlayLineVoice(int line)
	{
		if (voice == null)
		{
			SoundManager soundManager = UnityEngine.Object.FindFirstObjectByType<SoundManager>();
			if (soundManager != null)
			{
				voice = soundManager.Voice;
			}
		}
		if (voice != null)
		{
			voice.Stop();
			// HYPOTHESIS: the interpolated argument was lost (default(object));
			// the method's line parameter names the per-line voice clip.
			AudioClip clip = Resources.Load<AudioClip>($"Voice/Dialogue/{currentFile}/{line}");
			if (clip != null)
			{
				// HYPOTHESIS: the missing call was voice.clip = clip before Play().
				voice.clip = clip;
				voice.Play();
			}
		}
	}

	public void ShowDialogue(string fileName)
	{
		if (!isDialogue)
		{
			currentFile = fileName;
			TextAsset asset = GetLocalizedTextAsset(fileName);
			LoadDialogue(asset);
			OnOff(true);
			count = 0;
			NextDialogue();
		}
	}

	public void SetDialogueLine(int index, string text)
	{
		if (index >= 0 && dialogues != null && index < dialogues.Count)
		{
			dialogues[index].dialogue = text;
		}
	}

	public void FormatDialogueLine(int index, params object[] args)
	{
		if (index >= 0 && dialogues != null && index < dialogues.Count)
		{
			dialogues[index].dialogue = string.Format(dialogues[index].dialogue, args);
		}
	}

	public void SetDialogueEvents(Action<int> onLineStart)
	{
		OnDialogueLineStart = onLineStart;
	}

	public void SetDialogueEndEvent(Action onDialogueEnd)
	{
		OnDialogueEnd = onDialogueEnd;
	}

	private TextAsset GetLocalizedTextAsset(string fileName)
	{
		string path = "Dialogue/" + fileName;
		TextAsset asset = Resources.Load<TextAsset>(path);
		if (asset == null)
		{
			Debug.LogError("Resources/Dialogue/" + fileName + ".csv not found!");
		}
		return asset;
	}

	private void LoadDialogue(TextAsset csvFile)
	{
		dialogues.Clear();
		if (csvFile == null)
		{
			Debug.LogError("csvFile is null! Pass a CSV file.");
			return;
		}
		int language = PlayerPrefs.GetInt("Language", 1);
		if (language < 0 || language >= languageColumnPrefixes.Length)
		{
			language = 1;
		}
		string[] rows = csvFile.text.Split('\n', StringSplitOptions.None);
		// Row 0 is the CSV header; dialogue rows start at index 1.
		for (int i = 1; i < rows.Length; i++)
		{
			string trimmed = rows[i].Trim();
			if (string.IsNullOrEmpty(trimmed))
			{
				continue;
			}
			List<string> columns = ParseCsvLine(rows[i]);
			int nameIndex = language * 2 + 1;
			int dialogueIndex = nameIndex + 1;
			if (columns.Count <= dialogueIndex)
			{
				continue;
			}
			string speaker = columns[nameIndex].Trim();
			string line = columns[dialogueIndex].Trim();
			if (string.IsNullOrEmpty(line))
			{
				int english = Array.IndexOf(languageColumnPrefixes, "EN");
				int englishName = english * 2 + 1;
				int englishDialogue = englishName + 1;
				if (columns.Count > englishDialogue)
				{
					speaker = columns[englishName].Trim();
					line = columns[englishDialogue].Trim();
				}
			}
			if (speaker == "$")
			{
				speaker = "";
			}
			dialogues.Add(new Dialogue(speaker, line));
		}
	}

	private static List<string> ParseCsvLine(string line)
	{
		List<string> result = new List<string>();
		StringBuilder field = new StringBuilder();
		bool inQuotes = false;
		for (int i = 0; i < line.Length; i++)
		{
			char c = line[i];
			if (inQuotes)
			{
				if (c == '"')
				{
					if (i + 1 < line.Length && line[i + 1] == '"')
					{
						field.Append('"');
						i++;
					}
					else
					{
						inQuotes = false;
					}
				}
				else
				{
					field.Append(c);
				}
			}
			else if (c == '"')
			{
				inQuotes = true;
			}
			else if (c == ',')
			{
				result.Add(field.ToString());
				field.Clear();
			}
			else if (c != '\r')
			{
				field.Append(c);
			}
		}
		result.Add(field.ToString());
		return result;
	}

	private void OnOff(bool _flag)
	{
		DialogueBox_Normal.gameObject.SetActive(false);
		DialogueBox_Arin.gameObject.SetActive(false);
		DialogueBox_Narration.gameObject.SetActive(false);
		DialogueText.gameObject.SetActive(_flag);
		NameText.gameObject.SetActive(_flag);
		dialogueBlocker.SetActive(_flag);
		isDialogue = _flag;
		if (!_flag)
		{
			if (voice != null)
			{
				voice.Stop();
			}
			// HYPOTHESIS: the delegate invocations were stripped (empty if blocks
			// in baseline / Cpp2IL indirect-call notes); an empty speaker clears
			// the name plate when the dialogue closes.
			SpeakerChanged?.Invoke(string.Empty);
			Action onEnd = OnDialogueEnd;
			OnDialogueEnd = null;
			OnDialogueLineStart = null;
			onEnd?.Invoke();
		}
	}

	private void NextDialogue()
	{
		PlayerPrefs.GetInt("Language", 1);
		if (count >= dialogues.Count)
		{
			return;
		}
		Dialogue dialogue = dialogues[count];
		if (NameText != null)
		{
			NameText.text = dialogue.name;
		}
		bool isArin = dialogue.name == "아린" || dialogue.name == "Arin" || dialogue.name == "アリン" || dialogue.name == "雅琳";
		Image box;
		if (isArin)
		{
			box = DialogueBox_Arin;
		}
		else if (dialogue.name == "")
		{
			box = DialogueBox_Narration;
		}
		else
		{
			box = DialogueBox_Normal;
		}
		DialogueBox_Normal.gameObject.SetActive(false);
		DialogueBox_Arin.gameObject.SetActive(false);
		DialogueBox_Narration.gameObject.SetActive(false);
		box.gameObject.SetActive(true);

		RectTransform textRect = DialogueText.GetComponent<RectTransform>();
		// The baseline sets both sizeDelta and anchoredPosition from one default
		// Vector2 (Vector2.zero in the recovered IL).
		Vector2 reset = Vector2.zero;
		textRect.sizeDelta = reset;
		textRect.anchoredPosition = reset;

		// HYPOTHESIS: delegate payloads lost by Cpp2IL.
		SpeakerChanged?.Invoke(dialogue.name);
		CutCharsLeft = 0;
		HoldSeconds = 0f;
		OnDialogueLineStart?.Invoke(count);
		float hold = HoldSeconds;
		HoldSeconds = 0f;
		StartCoroutine(TypeDialogue(dialogue.dialogue, count, hold));
		count++;
	}

	private IEnumerator TypeDialogue(string dialogue, int line, float hold = 0f)
	{
		if (hold > 0f)
		{
			isHolding = true;
			Image[] boxes = new Image[3] { DialogueBox_Normal, DialogueBox_Arin, DialogueBox_Narration };
			bool[] wasOn = new bool[boxes.Length];
			for (int i = 0; i < boxes.Length; i++)
			{
				wasOn[i] = boxes[i].gameObject.activeSelf;
				boxes[i].gameObject.SetActive(false);
			}
			if (NameText != null)
			{
				NameText.gameObject.SetActive(false);
			}
			if (DialogueText != null)
			{
				DialogueText.gameObject.SetActive(false);
			}
			yield return new WaitForSecondsRealtime(hold);
			for (int j = 0; j < boxes.Length; j++)
			{
				boxes[j].gameObject.SetActive(wasOn[j]);
			}
			if (NameText != null)
			{
				NameText.gameObject.SetActive(true);
			}
			if (DialogueText != null)
			{
				DialogueText.gameObject.SetActive(true);
			}
			isHolding = false;
			boxes = null;
			wasOn = null;
		}

		isTyping = true;
		typedMarks = 0;
		DialogueText.text = "";
		PlayLineVoice(line);
		DialogueText.supportRichText = true;

		int baseSize = DialogueText.resizeTextForBestFit ? DialogueText.resizeTextMaxSize : DialogueText.fontSize;
		DialogueMarkup.Line markup = DialogueMarkup.Parse(dialogue, baseSize);
		int cut = CutCharsLeft;
		int shown = 0;
		int visible = markup.VisibleCount;
		// HYPOTHESIS: cut/shown/visible are the three surviving state machine
		// locals; cut counts characters that must be typed before the line may
		// be interrupted/skipped. The loop below reproduces the IL order:
		// pause items increment typedMarks, raise PauseMarkReached and wait
		// pauseTime unless Ctrl is held; letter items raise the visible count,
		// rebuild the rich-text prefix and wait the per-item interval (Ctrl-held
		// fast rate *0.05, Slow items *2.5 via DialogueMarkup.SlowFactor).
		bool fast = Input.GetKey(KeyCode.LeftControl) || Input.GetKey(KeyCode.RightControl);
		foreach (DialogueMarkup.Item item in markup.items)
		{
			if (item.pause)
			{
				typedMarks++;
				// HYPOTHESIS: PauseMarkReached payload order (typedMarks, line).
				PauseMarkReached?.Invoke(typedMarks, line);
				if (!fast)
				{
					yield return new WaitForSeconds(pauseTime);
				}
				continue;
			}
			shown++;
			DialogueText.text = markup.Build(shown);
			if (cut > 0 && shown >= cut)
			{
				// HYPOTHESIS: CutCharsLeft caps typed characters for this line.
				break;
			}
			if (shown >= visible)
			{
				break;
			}
			float interval = fast ? charInterval * 0.05f : charInterval;
			if (item.Slow)
			{
				interval *= DialogueMarkup.SlowFactor;
			}
			yield return new WaitForSeconds(interval);
		}

		isTyping = false;
		// HYPOTHESIS: LineTyped payload (current line index).
		LineTyped?.Invoke(line);
		if (fast)
		{
			yield return new WaitForSeconds(autoNextDelay);
			if (count >= dialogues.Count)
			{
				OnOff(false);
			}
			else
			{
				NextDialogue();
			}
		}
	}

	private IEnumerator AutoNextAfterSkip()
	{
		yield return new WaitForSeconds(autoNextDelay);
		if (count >= dialogues.Count)
		{
			OnOff(false);
		}
		else
		{
			NextDialogue();
		}
	}

	private void Update()
	{
		if (!isDialogue || isHolding)
		{
			return;
		}
		if (!Input.GetKeyDown(KeyCode.Space) && !Input.GetMouseButtonDown(0) && !Input.GetKeyDown(KeyCode.LeftControl) && !Input.GetKeyDown(KeyCode.RightControl))
		{
			return;
		}
		if (isTyping)
		{
			if (CutCharsLeft > 0)
			{
				StopAllCoroutines();
				isTyping = false;
				CutCharsLeft = 0;
			}
			else if (isTyping)
			{
				StopAllCoroutines();
				int index = count - 1;
				Dialogue dialogue = dialogues[index];
				DialogueMarkup.Line line = DialogueMarkup.Parse(dialogue.dialogue, BaseFontSize);
				DialogueText.text = line.Build(int.MaxValue);
				isTyping = false;
				Dialogue current = dialogues[index];
				int marks = current.dialogue.Split('#').Length - 1;
				int typed = typedMarks + 1;
				if (typed <= marks)
				{
					do
					{
						// HYPOTHESIS: the lost invocation's arguments; (mark, totalMarks).
						PauseMarkReached?.Invoke(typed, marks);
						typed++;
					}
					while (typed <= marks);
				}
				typedMarks = marks;
				// HYPOTHESIS: lost LineTyped payload.
				LineTyped?.Invoke(index);
				if (Input.GetKey(KeyCode.LeftControl) || Input.GetKey(KeyCode.RightControl))
				{
					StartCoroutine(AutoNextAfterSkip());
				}
				return;
			}
		}
		if (count >= dialogues.Count)
		{
			OnOff(false);
		}
		else
		{
			NextDialogue();
		}
	}
}

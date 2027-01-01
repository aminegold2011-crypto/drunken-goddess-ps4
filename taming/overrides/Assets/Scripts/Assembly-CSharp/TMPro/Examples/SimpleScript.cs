using UnityEngine;

namespace TMPro.Examples
{
	public class SimpleScript : MonoBehaviour
	{
		private TextMeshPro m_textMeshPro;

		private const string label = "The <#0050FF>count is: </color>{0:2}";

		private float m_frame;

		private void Start()
		{
			m_textMeshPro = base.gameObject.AddComponent<TextMeshPro>();
			m_textMeshPro.autoSizeTextContainer = true;
			m_textMeshPro.fontSize = 48f;
			m_textMeshPro.alignment = TextAlignmentOptions.Center;
			m_textMeshPro.textWrappingMode = TextWrappingModes.NoWrap;
		}

		// Reconstructed from recovered Assembly-CSharp.dll IL (SimpleScript::Update RVA 0xbf03c).
		// The Cpp2IL "Unmanaged memory load: [1829A7514]" / unresolved call @1803B3B70
		// artifacts carry no arguments into the visible IL; the surviving body is the two
		// field updates below. (The raw decompiler hallucinated an assignment of the literal
		// into a local named simpleScript; the IL shows it was Cpp2IL mis-typing ldstr label.)
		private void Update()
		{
			m_textMeshPro.SetText(label, m_frame);
			m_frame += Time.deltaTime;
		}
	}
}
